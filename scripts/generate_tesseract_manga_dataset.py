#!/usr/bin/env python3
"""Render synthetic English manga line images and exact Tesseract ground truth."""
from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FONT_CANDIDATES = {
    "anime_ace": ("AnimeAce2.0BB.ttf", "animeace2_reg.ttf", "animeace2_bld.ttf"),
    "komika_text": ("KOMTXT__.ttf", "KOMTXTB_.ttf", "KOMTXTK_.ttf"),
    "cc_wild_words": ("CCWildWords.ttf", "CC Wild Words.ttf", "WildWords.ttf"),
}


def find_font(font_dir: Path, key: str) -> Path:
    for filename in FONT_CANDIDATES[key]:
        candidate = font_dir / filename
        if candidate.is_file():
            return candidate
    expected = ", ".join(FONT_CANDIDATES[key])
    raise FileNotFoundError(f"Missing {key} font in {font_dir}; expected one of: {expected}")


def load_lines(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def render_line(text: str, font_path: Path, rng: random.Random, dpi_scale: int) -> Image.Image:
    size = rng.choice((28, 30, 32, 34, 36, 40, 44)) * dpi_scale
    font = ImageFont.truetype(str(font_path), size=size)
    probe = Image.new("L", (8, 8), 255)
    bounds = ImageDraw.Draw(probe).textbbox((0, 0), text, font=font)
    width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    pad_x, pad_y = 24 * dpi_scale, 18 * dpi_scale
    image = Image.new("L", (width + 2 * pad_x, height + 2 * pad_y), 255)
    draw = ImageDraw.Draw(image)
    draw.text(
        (pad_x - bounds[0], pad_y - bounds[1]),
        text,
        font=font,
        fill=rng.choice((0, 0, 10)),
        stroke_width=rng.choice((0, 0, 1)) * dpi_scale,
        stroke_fill=0,
    )
    if rng.random() < 0.25:
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.1, 0.45) * dpi_scale))
    if rng.random() < 0.25:
        image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.85, 1.15))
    if rng.random() < 0.15:
        image = image.rotate(
            rng.uniform(-1.0, 1.0),
            resample=Image.Resampling.BICUBIC,
            expand=True,
            fillcolor=255,
        )
    return image


def generate(
    fonts_dir: Path,
    corpus: Path,
    output: Path,
    samples_per_line: int = 8,
    seed: int = 20261225,
    dpi_scale: int = 1,
    font_families: tuple[str, ...] = tuple(FONT_CANDIDATES),
) -> int:
    if samples_per_line < 1:
        raise ValueError("samples_per_line must be >= 1")
    if dpi_scale < 1:
        raise ValueError("dpi_scale must be >= 1")
    lines = load_lines(corpus)
    if not lines:
        raise ValueError(f"Corpus is empty: {corpus}")

    unknown = set(font_families) - set(FONT_CANDIDATES)
    if unknown:
        raise ValueError(f"Unknown font families: {sorted(unknown)}")
    if not font_families:
        raise ValueError("Select at least one font family")
    fonts = {key: find_font(fonts_dir, key) for key in font_families}
    rng = random.Random(seed)
    total = 0
    for key, font_path in fonts.items():
        target = output / key
        target.mkdir(parents=True, exist_ok=True)
        for line_index, text in enumerate(lines):
            for variant in range(samples_per_line):
                stem = f"{line_index:05d}_{variant:02d}"
                render_line(text, font_path, rng, dpi_scale).save(target / f"{stem}.png", optimize=True)
                (target / f"{stem}.gt.txt").write_text(text, encoding="utf-8")
                total += 1
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts-dir", type=Path, default=Path("fonts"))
    parser.add_argument("--corpus", type=Path, default=Path("corpus/english_manga.txt"))
    parser.add_argument("--output", type=Path, default=Path("output/tesseract-manga-ground-truth"))
    parser.add_argument("--samples-per-line", type=int, default=8)
    parser.add_argument("--seed", type=int, default=20261225)
    parser.add_argument("--dpi-scale", type=int, default=1)
    parser.add_argument(
        "--font-families", nargs="+", choices=tuple(FONT_CANDIDATES),
        default=list(FONT_CANDIDATES),
        help="Font families to render (default: all configured families)",
    )
    args = parser.parse_args()
    total = generate(
        args.fonts_dir, args.corpus, args.output, args.samples_per_line,
        args.seed, args.dpi_scale, tuple(args.font_families),
    )
    print(f"Generated {total} PNG/.gt.txt pairs in {args.output}")


if __name__ == "__main__":
    main()

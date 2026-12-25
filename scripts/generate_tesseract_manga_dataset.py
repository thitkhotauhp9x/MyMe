#!/usr/bin/env python3
"""Render synthetic English manga OCR samples and validate printable-ASCII coverage."""
from __future__ import annotations

import argparse
import random
import string
from collections import Counter
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FONT_CANDIDATES = {
    "anime_ace": ("AnimeAce2.0BB.ttf", "animeace2_reg.ttf", "animeace2_bld.ttf"),
    "komika_text": ("KOMTXT__.ttf", "KOMTXTB_.ttf", "KOMTXTK_.ttf"),
    "cc_wild_words": ("CCWildWords.ttf", "CC Wild Words.ttf", "WildWords.ttf"),
}
# Printable ASCII: space through tilde (95 code points).
REQUIRED_CHARACTERS = "".join(chr(codepoint) for codepoint in range(32, 127))


def find_fonts(font_dir: Path, key: str) -> list[Path]:
    candidates = [font_dir / name for name in FONT_CANDIDATES[key]]
    matches = [path for path in candidates if path.is_file()]
    if key == "komika_text":
        # The DaFont package contains multiple named styles; use every TTF it provides.
        matches = sorted(set(matches + list(font_dir.glob("*.ttf"))))
    if not matches:
        expected = ", ".join(FONT_CANDIDATES[key])
        raise FileNotFoundError(f"Missing {key} font in {font_dir}; expected one of: {expected}")
    return matches


def font_character_set(font_path: Path) -> set[str]:
    font = TTFont(font_path, lazy=True)
    try:
        cmap = font.getBestCmap() or {}
        return {chr(codepoint) for codepoint in cmap if 32 <= codepoint <= 126}
    finally:
        font.close()


def validate_font_coverage(font_path: Path, required: str = REQUIRED_CHARACTERS) -> None:
    available = font_character_set(font_path)
    missing = sorted(set(required) - available)
    if missing:
        readable = " ".join(repr(char) for char in missing)
        raise ValueError(f"{font_path.name} is missing required printable-ASCII glyphs: {readable}")


def load_lines(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def build_character_coverage_lines(min_occurrences: int, line_width: int = 80) -> list[str]:
    if min_occurrences < 1:
        raise ValueError("min_char_occurrences must be >= 1")
    stream = REQUIRED_CHARACTERS * min_occurrences
    return [stream[index:index + line_width] for index in range(0, len(stream), line_width)]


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
    font_families: tuple[str, ...] = ("komika_text",),
    include_character_coverage: bool = True,
    min_char_occurrences: int = 100,
) -> int:
    if samples_per_line < 1:
        raise ValueError("samples_per_line must be >= 1")
    if dpi_scale < 1:
        raise ValueError("dpi_scale must be >= 1")
    unknown = set(font_families) - set(FONT_CANDIDATES)
    if unknown:
        raise ValueError(f"Unknown font families: {sorted(unknown)}")
    if not font_families:
        raise ValueError("Select at least one font family")

    lines = load_lines(corpus)
    if not lines:
        raise ValueError(f"Corpus is empty: {corpus}")
    if include_character_coverage:
        lines.extend(build_character_coverage_lines(min_char_occurrences))

    rng = random.Random(seed)
    total = 0
    for key in font_families:
        for font_path in find_fonts(fonts_dir, key):
            validate_font_coverage(font_path)
            style = font_path.stem.replace(" ", "_")
            target = output / key / style
            target.mkdir(parents=True, exist_ok=True)
            for line_index, text in enumerate(lines):
                for variant in range(samples_per_line):
                    stem = f"{line_index:05d}_{variant:02d}"
                    render_line(text, font_path, rng, dpi_scale).save(
                        target / f"{stem}.png", optimize=True
                    )
                    (target / f"{stem}.gt.txt").write_text(text, encoding="utf-8")
                    total += 1

    if include_character_coverage:
        report = {
            "required_character_count": len(REQUIRED_CHARACTERS),
            "minimum_occurrences_per_character_per_style": min_char_occurrences,
            "font_styles": sum(len(find_fonts(fonts_dir, key)) for key in font_families),
            "character_set": REQUIRED_CHARACTERS,
        }
        import json
        (output / "character-coverage.json").write_text(
            json.dumps(report, ensure_ascii=True, indent=2) + "\\n", encoding="utf-8"
        )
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
        default=["komika_text"],
        help="Font families to render (default: komika_text)",
    )
    parser.add_argument("--min-char-occurrences", type=int, default=100)
    parser.add_argument(
        "--no-character-coverage", action="store_true",
        help="Skip the printable-ASCII character coverage corpus",
    )
    args = parser.parse_args()
    total = generate(
        args.fonts_dir, args.corpus, args.output, args.samples_per_line,
        args.seed, args.dpi_scale, tuple(args.font_families),
        not args.no_character_coverage, args.min_char_occurrences,
    )
    print(f"Generated {total} PNG/.gt.txt pairs in {args.output}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Convert downloaded website images to PDF with ImageMagick, then EPUB with calibre."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import zipfile
from pathlib import Path


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tif", ".tiff", ".avif", ".svg", ".ico",
}


def natural_key(path: Path) -> list[tuple[int, int | str]]:
    """Sort numbered filenames naturally (page-2 before page-10)."""
    return [
        (0, int(part)) if part.isdigit() else (1, part.lower())
        for part in re.split(r"(\d+)", path.name)
    ]


def list_images(image_dir: Path) -> list[Path]:
    if not image_dir.is_dir():
        raise ValueError(f"Image directory does not exist: {image_dir}")
    images = sorted(
        (
            path.resolve()
            for path in image_dir.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        ),
        key=natural_key,
    )
    if not images:
        raise ValueError(f"No supported images found in: {image_dir}")
    return images


def find_imagemagick() -> str:
    """Prefer ImageMagick 7's magick command; support ImageMagick 6's convert."""
    executable = shutil.which("magick") or shutil.which("convert")
    if executable is None:
        raise RuntimeError("ImageMagick was not found. Install ImageMagick first.")
    return executable


def images_to_pdf(images: list[Path], pdf_path: Path) -> int:
    """Combine images into a multipage PDF, preserving natural order and aspect ratio."""
    if not images:
        raise ValueError("Cannot create a PDF without images.")

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        find_imagemagick(),
        *(str(path.resolve()) for path in images),
        "-auto-orient",
        "-background", "white",
        "-alpha", "remove",
        "-alpha", "off",
        "-density", "96",
        "-units", "PixelsPerInch",
        "-adjoin",
        str(pdf_path.resolve()),
    ]
    subprocess.run(command, check=True)
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        raise RuntimeError(f"ImageMagick did not create a valid PDF: {pdf_path}")
    return len(images)


def pdf_to_epub(pdf_path: Path, epub_path: Path, title: str) -> None:
    """Use calibre's pdftohtml PDF engine to import the PDF into EPUB."""
    executable = shutil.which("ebook-convert")
    if executable is None:
        raise RuntimeError("calibre's ebook-convert command was not found. Install calibre first.")
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        raise ValueError(f"Input PDF does not exist or is empty: {pdf_path}")

    epub_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        executable,
        str(pdf_path.resolve()),
        str(epub_path.resolve()),
        "--pdf-engine", "pdftohtml",
        "--epub-version", "3",
        "--title", title,
    ]
    subprocess.run(command, check=True)
    if not epub_path.is_file() or epub_path.stat().st_size == 0:
        raise RuntimeError(f"calibre did not create an EPUB: {epub_path}")

    if not zipfile.is_zipfile(epub_path):
        raise RuntimeError(f"calibre output is not a valid EPUB ZIP container: {epub_path}")
    with zipfile.ZipFile(epub_path) as archive:
        if "mimetype" not in archive.namelist():
            raise RuntimeError("calibre output is missing the EPUB mimetype entry.")
        if archive.read("mimetype") != b"application/epub+zip":
            raise RuntimeError("calibre output has an invalid EPUB mimetype.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("output/images"))
    parser.add_argument("--pdf", type=Path, default=Path("output/website-images.pdf"))
    parser.add_argument("--epub", type=Path, default=Path("output/website-images.epub"))
    parser.add_argument("--title", default="Website Images")
    args = parser.parse_args()

    images = list_images(args.input_dir)
    page_count = images_to_pdf(images, args.pdf)
    pdf_to_epub(args.pdf, args.epub, args.title)
    print(f"Created PDF with ImageMagick: {args.pdf} ({page_count} image pages)")
    print(f"Created EPUB with calibre: {args.epub}")
    print("calibre PDF engine: pdftohtml (PDF text/image extraction; layout may reflow)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

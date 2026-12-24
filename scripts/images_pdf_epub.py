#!/usr/bin/env python3
"""Create a fixed-layout EPUB from downloaded images via an intermediate PDF."""

from __future__ import annotations

import argparse
import io
import html
import re
import tempfile
import zipfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fitz
from PIL import Image, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".avif", ".svg", ".ico"}
MIMETYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".avif": "image/avif",
}


def natural_key(path: Path) -> list[tuple[int, int | str]]:
    return [
        (0, int(part)) if part.isdigit() else (1, part.lower())
        for part in re.split(r"(\d+)", path.name)
    ]


def open_source_image(image_path: Path) -> Image.Image:
    if image_path.suffix.lower() == ".svg":
        try:
            import cairosvg
        except ImportError as exc:
            raise RuntimeError("SVG input requires cairosvg; install it with pip.") from exc
        png_data = cairosvg.svg2png(url=str(image_path))
        return Image.open(io.BytesIO(png_data))
    return Image.open(image_path)


def list_images(image_dir: Path) -> list[Path]:
    if not image_dir.is_dir():
        raise ValueError(f"Image directory does not exist: {image_dir}")
    images = sorted(
        (path for path in image_dir.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
        key=natural_key,
    )
    if not images:
        raise ValueError(f"No supported images found in: {image_dir}")
    return images


def images_to_pdf(images: list[Path], pdf_path: Path) -> int:
    """Place each source image on its own PDF page without cropping or stretching."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    page_count = 0
    pdf = canvas.Canvas(str(pdf_path), pageCompression=1)
    try:
        for image_path in images:
            with open_source_image(image_path) as source:
                image = ImageOps.exif_transpose(source)
                image.load()
                width_px, height_px = image.size
                if width_px < 1 or height_px < 1:
                    raise ValueError(f"Invalid image dimensions: {image_path}")
                # 96 CSS pixels per inch; preserve the image's exact aspect ratio.
                page_width = width_px * 72 / 96
                page_height = height_px * 72 / 96
                if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    background = Image.new("RGB", rgba.size, "white")
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    image = background
                else:
                    image = image.convert("RGB")
                pdf.setPageSize((page_width, page_height))
                pdf.drawImage(ImageReader(image), 0, 0, width=page_width, height=page_height, preserveAspectRatio=True)
                pdf.showPage()
                page_count += 1
    finally:
        pdf.save()
    return page_count


def pdf_to_epub(pdf_path: Path, epub_path: Path, title: str) -> int:
    """Render each PDF page as a fixed-layout XHTML page in an EPUB 3 package."""
    epub_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="myme-epub-") as temp_name:
        temp_dir = Path(temp_name)
        page_assets: list[tuple[str, int, int]] = []
        document = fitz.open(pdf_path)
        try:
            if document.page_count == 0:
                raise ValueError("The intermediate PDF contains no pages.")
            for index, page in enumerate(document, start=1):
                pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False, colorspace=fitz.csRGB)
                filename = f"page-{index:04d}.jpg"
                pixmap.save(temp_dir / filename, jpg_quality=92)
                page_assets.append((filename, pixmap.width, pixmap.height))
        finally:
            document.close()

        safe_title = html.escape(title, quote=True)
        identifier = f"urn:uuid:{uuid.uuid4()}"
        modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        page_count = len(page_assets)
        container = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""

        manifest_items = [
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
            '<item id="css" href="styles/book.css" media-type="text/css"/>',
        ]
        spine_items = []
        nav_items = []
        page_list_items = []
        xhtml_pages: list[tuple[str, str]] = []

        for index, (filename, width, height) in enumerate(page_assets, start=1):
            image_id = f"img{index}"
            page_id = f"page{index}"
            image_href = f"images/{filename}"
            page_href = f"text/page-{index:04d}.xhtml"
            properties = ' properties="cover-image"' if index == 1 else ""
            manifest_items.append(
                f'<item id="{image_id}" href="{image_href}" media-type="image/jpeg"{properties}/>'
            )
            manifest_items.append(
                f'<item id="{page_id}" href="{page_href}" media-type="application/xhtml+xml"/>'
            )
            spine_items.append(f'<itemref idref="{page_id}"/>')
            nav_items.append(f'<li><a href="{page_href}">Page {index}</a></li>')
            page_list_items.append(f'<li><a href="{page_href}">{index}</a></li>')
            page_xhtml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head>
  <title>Page {index}</title>
  <meta name="viewport" content="width={width}, height={height}"/>
  <link rel="stylesheet" type="text/css" href="../styles/book.css"/>
</head>
<body><section epub:type="bodymatter"><img src="../{image_href}" alt="Page {index}" width="{width}" height="{height}"/></section></body>
</html>"""
            xhtml_pages.append((page_href, page_xhtml))

        nav_xhtml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>Contents</title></head>
<body><nav epub:type="toc" id="toc"><h1>Contents</h1><ol>{''.join(nav_items)}</ol></nav>
<nav epub:type="page-list" hidden="hidden"><h2>Pages</h2><ol>{''.join(page_list_items)}</ol></nav></body>
</html>"""
        package = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id" xml:lang="en">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="book-id">{identifier}</dc:identifier>
    <dc:title>{safe_title}</dc:title><dc:language>und</dc:language>
    <meta property="dcterms:modified">{modified}</meta>
    <meta property="rendition:layout">pre-paginated</meta>
    <meta property="rendition:orientation">auto</meta>
    <meta property="rendition:spread">auto</meta>
  </metadata>
  <manifest>{''.join(manifest_items)}</manifest>
  <spine page-progression-direction="ltr">{''.join(spine_items)}</spine>
</package>"""
        css = """html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; }
body { background: #fff; }
section { display: flex; width: 100%; height: 100%; align-items: center; justify-content: center; }
img { display: block; width: 100%; height: 100%; object-fit: contain; }"""

        with zipfile.ZipFile(epub_path, "w") as archive:
            archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
            archive.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
            archive.writestr("EPUB/package.opf", package, compress_type=zipfile.ZIP_DEFLATED)
            archive.writestr("EPUB/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
            archive.writestr("EPUB/styles/book.css", css, compress_type=zipfile.ZIP_DEFLATED)
            for filename, _, _ in page_assets:
                archive.write(temp_dir / filename, f"EPUB/images/{filename}", compress_type=zipfile.ZIP_DEFLATED)
            for page_href, page_xhtml in xhtml_pages:
                archive.writestr(f"EPUB/{page_href}", page_xhtml, compress_type=zipfile.ZIP_DEFLATED)

    with zipfile.ZipFile(epub_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("EPUB archive validation failed.")
        if archive.namelist()[0] != "mimetype":
            raise ValueError("EPUB package is invalid: mimetype must be the first entry.")
    return page_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("output/images"))
    parser.add_argument("--pdf", type=Path, default=Path("output/website-images.pdf"))
    parser.add_argument("--epub", type=Path, default=Path("output/website-images.epub"))
    parser.add_argument("--title", default="Website Images")
    args = parser.parse_args()

    images = list_images(args.input_dir)
    pdf_pages = images_to_pdf(images, args.pdf)
    epub_pages = pdf_to_epub(args.pdf, args.epub, args.title)
    if pdf_pages != epub_pages or epub_pages != len(images):
        raise SystemExit(
            f"Page-count mismatch: images={len(images)}, PDF={pdf_pages}, EPUB={epub_pages}"
        )
    print(f"Created PDF: {args.pdf} ({pdf_pages} pages)")
    print(f"Created fixed-layout EPUB: {args.epub} ({epub_pages} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import fitz
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import images_pdf_epub as converter


class ImagesPdfEpubTests(unittest.TestCase):
    def test_natural_image_order(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("page-10.png", "page-2.png", "page-1.png"):
                Image.new("RGB", (20, 30), "white").save(root / name)
            self.assertEqual(
                [path.name for path in converter.list_images(root)],
                ["page-1.png", "page-2.png", "page-10.png"],
            )

    def test_images_pdf_and_fixed_layout_epub_page_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            images = root / "images"
            images.mkdir()
            Image.new("RGB", (120, 180), "red").save(images / "001.png")
            Image.new("RGB", (180, 120), "blue").save(images / "002.png")
            pdf_path = root / "book.pdf"
            epub_path = root / "book.epub"

            source_images = converter.list_images(images)
            pdf_pages = converter.images_to_pdf(source_images, pdf_path)
            epub_pages = converter.pdf_to_epub(pdf_path, epub_path, "Test Gallery")

            self.assertEqual(pdf_pages, 2)
            self.assertEqual(epub_pages, 2)
            with fitz.open(pdf_path) as pdf:
                self.assertEqual(pdf.page_count, 2)
            with zipfile.ZipFile(epub_path) as epub:
                names = epub.namelist()
                self.assertEqual(names[0], "mimetype")
                self.assertEqual(epub.read("mimetype"), b"application/epub+zip")
                package = epub.read("EPUB/package.opf").decode("utf-8")
                self.assertIn('property="rendition:layout">pre-paginated', package)
                self.assertEqual(len([name for name in names if name.endswith(".xhtml") and "/text/" in name]), 2)
                self.assertEqual(len([name for name in names if name.endswith(".jpg") and "/images/" in name]), 2)


if __name__ == "__main__":
    unittest.main()

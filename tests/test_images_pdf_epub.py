import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import images_pdf_epub as converter


class ImagesPdfEpubTests(unittest.TestCase):
    def test_natural_image_order(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("page-10.png", "page-2.png", "page-1.png", "notes.txt"):
                (root / name).write_bytes(b"test")
            self.assertEqual(
                [path.name for path in converter.list_images(root)],
                ["page-1.png", "page-2.png", "page-10.png"],
            )

    def test_images_to_pdf_uses_imagemagick_and_preserves_order(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            log = root / "imagemagick-args.txt"
            fake_magick = bin_dir / "magick"
            fake_magick.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys\n"
                f"pathlib.Path({str(log)!r}).write_text('\\n'.join(sys.argv[1:]))\n"
                "pathlib.Path(sys.argv[-1]).write_bytes(b'%PDF-fake')\n",
                encoding="utf-8",
            )
            fake_magick.chmod(fake_magick.stat().st_mode | stat.S_IXUSR)
            images = [root / "01.png", root / "02.png"]
            for image in images:
                image.write_bytes(b"fake-image")
            pdf_path = root / "result.pdf"

            with patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}):
                count = converter.images_to_pdf(images, pdf_path)

            args = log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(count, 2)
            self.assertEqual(args[0:2], [str(images[0]), str(images[1])])
            self.assertIn("-auto-orient", args)
            self.assertIn("-adjoin", args)
            self.assertEqual(args[-1], str(pdf_path.resolve()))
            self.assertTrue(pdf_path.exists())

    def test_pdf_to_epub_uses_calibre_pdftohtml_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            log = root / "calibre-args.txt"
            fake_calibre = bin_dir / "ebook-convert"
            fake_calibre.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, sys, zipfile\n"
                f"pathlib.Path({str(log)!r}).write_text('\\n'.join(sys.argv[1:]))\n"
                "with zipfile.ZipFile(sys.argv[2], 'w') as z:\n"
                " z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)\n",
                encoding="utf-8",
            )
            fake_calibre.chmod(fake_calibre.stat().st_mode | stat.S_IXUSR)
            pdf_path = root / "input.pdf"
            epub_path = root / "output.epub"
            pdf_path.write_bytes(b"%PDF-fake")

            with patch.dict(os.environ, {"PATH": f"{bin_dir}:{os.environ['PATH']}"}):
                converter.pdf_to_epub(pdf_path, epub_path, "Test Gallery")

            args = log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(args[0], str(pdf_path.resolve()))
            self.assertEqual(args[1], str(epub_path.resolve()))
            self.assertEqual(args[args.index("--pdf-engine") + 1], "pdftohtml")
            self.assertEqual(args[args.index("--epub-version") + 1], "3")
            self.assertEqual(args[args.index("--title") + 1], "Test Gallery")
            with zipfile.ZipFile(epub_path) as epub:
                self.assertEqual(epub.read("mimetype"), b"application/epub+zip")

    def test_empty_image_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                converter.list_images(Path(temp))


if __name__ == "__main__":
    unittest.main()

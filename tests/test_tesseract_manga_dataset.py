from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_tesseract_manga_dataset.py"


def find_system_font() -> Path:
    candidates = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    )
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError("CI image must provide DejaVu Sans or Liberation Sans for fixture tests")


class DatasetGeneratorTests(unittest.TestCase):
    def test_generates_exact_image_and_ground_truth_pairs(self) -> None:
        source_font = find_system_font()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fonts = root / "fonts"
            fonts.mkdir()
            names = {
                "AnimeAce2.0BB.ttf",
                "KOMTXT__.ttf",
                "CCWildWords.ttf",
            }
            for name in names:
                shutil.copyfile(source_font, fonts / name)
            corpus = root / "corpus.txt"
            corpus.write_text("I KNOW, RIGHT?\nTAKE IT OFF QUICKLY!\n", encoding="utf-8")
            output = root / "output"
            result = subprocess.run(
                [
                    sys.executable, str(SCRIPT),
                    "--fonts-dir", str(fonts),
                    "--corpus", str(corpus),
                    "--output", str(output),
                    "--samples-per-line", "2",
                    "--seed", "123",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Generated 12 PNG/.gt.txt pairs", result.stdout)
            images = sorted(output.rglob("*.png"))
            labels = sorted(output.rglob("*.gt.txt"))
            self.assertEqual(len(images), 12)
            self.assertEqual(len(labels), 12)
            for label in labels:
                expected = label.read_text(encoding="utf-8")
                self.assertIn(expected, {"I KNOW, RIGHT?", "TAKE IT OFF QUICKLY!"})
                image = label.with_suffix("").with_suffix(".png")
                self.assertTrue(image.is_file(), f"Missing image for {label}")
                self.assertGreater(ImageFont.truetype(str(source_font), 24).getbbox(expected)[2], 0)

    def test_fails_with_actionable_error_when_font_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            corpus = root / "corpus.txt"
            corpus.write_text("HELLO!\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable, str(SCRIPT),
                    "--fonts-dir", str(root / "empty-fonts"),
                    "--corpus", str(corpus),
                    "--output", str(root / "output"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing anime_ace font", result.stderr)


if __name__ == "__main__":
    unittest.main()

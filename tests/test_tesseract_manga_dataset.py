from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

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
    def test_generates_pairs_and_printable_ascii_coverage_report(self) -> None:
        source_font = find_system_font()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fonts = root / "fonts"
            fonts.mkdir()
            shutil.copyfile(source_font, fonts / "KOMTXT__.ttf")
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
                    "--font-families", "komika_text",
                    "--min-char-occurrences", "2",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Generated", result.stdout)
            images = sorted(output.rglob("*.png"))
            labels = sorted(output.rglob("*.gt.txt"))
            self.assertEqual(len(images), len(labels))
            self.assertGreater(len(images), 0)
            for image in images:
                self.assertTrue(image.with_suffix(".gt.txt").is_file())
            report = json.loads((output / "character-coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(report["required_character_count"], 95)
            self.assertEqual(report["minimum_occurrences_per_character_per_style"], 2)
            font = TTFont(source_font)
            try:
                cmap = font.getBestCmap()
                self.assertTrue(all(ord(char) in cmap for char in report["character_set"]))
            finally:
                font.close()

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
                    "--font-families", "komika_text",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing komika_text font", result.stderr)


if __name__ == "__main__":
    unittest.main()

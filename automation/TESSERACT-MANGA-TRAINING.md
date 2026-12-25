# Tesseract English Manga Training Data

## Purpose

Generate synthetic, single-line English manga/comic OCR samples with exact UTF-8 .gt.txt labels. The current workflow targets Komika Text and uses every TTF style file in the downloaded package.

## Character coverage

The generator adds a dedicated printable-ASCII coverage corpus by default:

- Uppercase A–Z and lowercase a–z
- Digits 0–9
- ASCII punctuation and symbols, including brackets, quotes and operators
- Space (ASCII 32)

This is the 95-character printable ASCII range (U+0020–U+007E). Each character occurs at least 100 times in the source coverage corpus for every font style. The generator validates each TTF's character map with fontTools before rendering and writes character-coverage.json.

This does not claim coverage of accented Latin, typographic Unicode punctuation, Japanese text, or every glyph used in manga. Add those explicitly if they are in the target OCR scope. Glyph presence and ground-truth coverage are not the same as OCR accuracy.

## Local usage

Install Python 3.12+, Pillow and fontTools:

```bash
python -m pip install Pillow fonttools
python scripts/generate_tesseract_manga_dataset.py \
  --fonts-dir fonts/komika_text \
  --corpus corpus/english_manga.txt \
  --output output/tesseract-manga-ground-truth \
  --samples-per-line 8 \
  --font-families komika_text \
  --min-char-occurrences 100
```

The 50-line dialogue corpus is supplemented by the character-coverage corpus. With 10 Komika TTF styles and eight variants per line, the expected output is approximately 13,520 PNG/label pairs (subject to the exact font files present). Each style is written to its own directory.

## GitHub Actions

Open **Actions → Generate Tesseract Manga Training Data → Run workflow**. Select samples per line and seed. The workflow downloads the Komika Text package from DaFont at runtime, validates the expected archive files, checks each TTF's printable-ASCII glyph map, generates dialogue and character-coverage samples, verifies PNG/label pairs and the coverage report, then uploads tesseract-manga-training-data as a 7-day artifact.

The unit tests use a temporary system-font fixture to test generator behavior. They do not establish the glyph coverage or OCR quality of the actual Komika fonts.

## Privacy and licensing

Do not commit font binaries unless redistribution is allowed. The workflow downloads Komika Text into the ephemeral GitHub runner and does not commit the font binaries. Verify the author's full license terms before commercial redistribution. Anime Ace and CC Wild Words are not downloaded by this workflow.

## Tesseract training boundary

This workflow creates the image/ground-truth dataset only. It does not run tesstrain or publish a .traineddata model. Model fine-tuning is a separate stage and should follow validation of the generated samples and preparation of a page-level held-out real-manga evaluation set.

## Quality checks

- Every PNG must have a corresponding .gt.txt file.
- All printable ASCII glyphs must exist in each selected font's cmap.
- Every printable ASCII character must occur at least the configured minimum in generated ground truth per style.
- Ground-truth text is written from the source corpus, not OCR output.
- Split evaluation data by source page, not random line crops.
- Compare baseline eng and fine-tuned model using CER and WER on unseen real manga pages.

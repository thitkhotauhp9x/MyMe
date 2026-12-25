# Tesseract English Manga Training Data

## Purpose

Generate synthetic, single-line English manga/comic OCR samples initially for Komika Text, with Anime Ace 2.0 BB and CC Wild Words planned as additional licensed font families. Each PNG has a matching UTF-8 `.gt.txt` file.

## Local usage

Install Python 3.12+ and Pillow:

```bash
python -m pip install Pillow
python scripts/generate_tesseract_manga_dataset.py \
  --fonts-dir fonts \
  --corpus corpus/english_manga.txt \
  --output output/tesseract-manga-ground-truth \
  --samples-per-line 8
```

The current corpus has 50 lines. With Komika Text and eight variants per line, the expected output is 400 PNG/label pairs. When all three font families are later configured, this scales to 1,200 pairs. The generator uses a fixed default seed for reproducibility.

## GitHub Actions

Open **Actions → Generate Tesseract Manga Training Data → Run workflow**. Select samples per line and seed. The workflow downloads Komika Text from DaFont at runtime, validates its Regular/Bold/Italic/Bold Italic files, generates the dataset, and uploads `tesseract-manga-training-data` as a 7-day artifact.

The PR workflow runs Python compilation and unit tests using temporary system-font fixtures. Those fixtures test the pipeline only; they are not substituted for the three target fonts in the actual dataset.

## Privacy and licensing

Do not commit font binaries unless redistribution is allowed. The workflow downloads Komika Text into the ephemeral GitHub runner and does not commit the font binaries. DaFont labels this package 100% Free; verify the author's full license terms before commercial redistribution. Anime Ace and CC Wild Words are not downloaded by this workflow.

## Tesseract training boundary

This workflow creates the image/ground-truth dataset only. It does not run `tesstrain` or publish a `.traineddata` model. Model fine-tuning is a separate, resource-intensive stage and should be added after validating the generated samples and preparing a page-level held-out real-manga evaluation set.

## Quality checks

- Every PNG must have a corresponding `.gt.txt` file.
- Ground-truth text is written from the source corpus, not OCR output.
- Split evaluation data by source page, not random line crops.
- Compare baseline `eng` and fine-tuned model using CER and WER on unseen real manga pages.

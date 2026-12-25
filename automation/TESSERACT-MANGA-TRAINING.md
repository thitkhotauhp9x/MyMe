# Tesseract English Manga Training Data

## Purpose

Generate synthetic, single-line English manga/comic OCR samples for three font families: Anime Ace 2.0 BB, Komika Text, and CC Wild Words. Each PNG has a matching UTF-8 `.gt.txt` file.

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

The current corpus has 50 lines. With all three fonts and eight variants per line, the expected output is 1,200 PNG/label pairs. The generator uses a fixed default seed for reproducibility.

## GitHub Actions

Open **Actions → Generate Tesseract Manga Training Data → Run workflow**. Select samples per line and seed. The workflow validates the three font assets, generates the dataset, and uploads `tesseract-manga-training-data` as a 7-day artifact.

The PR workflow runs Python compilation and unit tests using temporary system-font fixtures. Those fixtures test the pipeline only; they are not substituted for the three target fonts in the actual dataset.

## Privacy and licensing

Do not commit font binaries unless redistribution is allowed. The repository workflow requires the font files to be made available in `fonts/` by an authorized method before dispatch. Check the exact font edition and license for each family.

## Tesseract training boundary

This workflow creates the image/ground-truth dataset only. It does not run `tesstrain` or publish a `.traineddata` model. Model fine-tuning is a separate, resource-intensive stage and should be added after validating the generated samples and preparing a page-level held-out real-manga evaluation set.

## Quality checks

- Every PNG must have a corresponding `.gt.txt` file.
- Ground-truth text is written from the source corpus, not OCR output.
- Split evaluation data by source page, not random line crops.
- Compare baseline `eng` and fine-tuned model using CER and WER on unseen real manga pages.

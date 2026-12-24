# Offline Beauty Filter

Process an existing video offline with three subtle effects:

- Skin smoothing (edge-preserving bilateral filtering, blended through a conservative skin mask).
- Skin brightening (small luminance lift restricted to the skin mask).
- Teeth whitening (heuristic smile-region and bright/low-saturation pixel detection).

## Run locally

Requirements: Python 3.12+, FFmpeg.

```bash
python -m pip install -r requirements.txt
python beauty_filter.py input.mp4 output.mp4 --strength 1.0 --detect-every 12
```

The input is read-only. The output is a new H.264 MP4 with the original audio stream remuxed as AAC.

## Run in MyMe GitHub Actions

1. Open **Actions → Offline Beauty Filter → Run workflow**.
2. Provide a direct HTTPS URL that downloads the video file (not a webpage or a Google Drive preview page).
3. Choose intensity (0–1.5) and detection interval.
4. Download the `beauty-filtered-video` artifact after the run completes.

The workflow enforces a 500 MiB download limit and retains the output artifact for 7 days. Do not use a public URL for private or sensitive footage; use an approved private storage URL only if its access method is configured securely. The workflow input itself is visible to repository users with Actions access.

## Limitations

The current face detector is OpenCV Haar Cascade and the teeth detector is heuristic, not semantic teeth segmentation. Side profiles, occlusion, large head movement, and multiple faces can reduce accuracy. This version processes the largest detected face and is intended as a baseline, not a production-grade beauty model.

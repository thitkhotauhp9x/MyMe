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
2. **The repository must be private.** MyMe is currently public, so the video-processing job is intentionally skipped to prevent exposing source footage or output artifacts.
3. In **Settings → Secrets and variables → Actions**, add a repository secret named `BEAUTY_VIDEO_URL` containing a direct HTTPS download URL to the video. Prefer a short-lived signed URL from private storage.
4. Choose intensity (0–1.5) and detection interval in the workflow dispatch form.
5. Download the `beauty-filtered-video` artifact after the run completes.

The workflow enforces a 500 MiB download limit and retains the output artifact for 7 days. The URL is read from a GitHub Actions secret rather than a visible workflow input. Do not put private footage or signed download URLs in this public repository, commit history, workflow inputs, or logs.

## Limitations

The current face detector is OpenCV Haar Cascade and the teeth detector is heuristic, not semantic teeth segmentation. Side profiles, occlusion, large head movement, and multiple faces can reduce accuracy. This version processes the largest detected face and is intended as a baseline, not a production-grade beauty model.

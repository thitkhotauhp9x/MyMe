#!/usr/bin/env python3
"""Offline natural beauty filter for video: subtle skin smoothing/brightening and teeth whitening."""
from __future__ import annotations

import argparse
import os
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np


def feather(mask: np.ndarray, sigma: float = 3.0) -> np.ndarray:
    return cv2.GaussianBlur(mask, (0, 0), sigma).astype(np.float32) / 255.0


def process_frame(
    frame: np.ndarray,
    face_box: tuple[int, int, int, int] | None,
    smile_cascade: cv2.CascadeClassifier,
    strength: float = 1.0,
) -> np.ndarray:
    if face_box is None or strength <= 0:
        return frame

    height, width = frame.shape[:2]
    x, y, face_w, face_h = face_box
    x1, x2 = max(0, x + int(.08 * face_w)), min(width, x + int(.92 * face_w))
    y1, y2 = max(0, y + int(.16 * face_h)), min(height, y + int(.94 * face_h))
    if x2 <= x1 or y2 <= y1:
        return frame

    roi = frame[y1:y2, x1:x2].copy()
    roi_h, roi_w = roi.shape[:2]

    # Conservative YCrCb skin mask; keep eyes and mouth outside the smoothing area.
    ycrcb = cv2.cvtColor(roi, cv2.COLOR_BGR2YCrCb)
    skin = cv2.inRange(
        ycrcb, np.array([25, 132, 75], np.uint8),
        np.array([250, 180, 138], np.uint8),
    )
    allowed = np.zeros((roi_h, roi_w), np.uint8)
    cv2.ellipse(
        allowed, (roi_w // 2, int(roi_h * .48)),
        (max(1, int(roi_w * .43)), max(1, int(roi_h * .48))),
        0, 0, 360, 255, -1,
    )
    cv2.rectangle(allowed, (int(roi_w * .08), int(roi_h * .28)),
                  (int(roi_w * .92), int(roi_h * .48)), 0, -1)
    cv2.rectangle(allowed, (int(roi_w * .18), int(roi_h * .67)),
                  (int(roi_w * .82), int(roi_h * .84)), 0, -1)
    skin = cv2.bitwise_and(skin, allowed)
    skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = feather(skin, 4.0)[:, :, None] * (0.34 * strength)

    reduced = cv2.resize(
        roi, (max(1, roi_w // 2), max(1, roi_h // 2)),
        interpolation=cv2.INTER_AREA,
    )
    softened = cv2.bilateralFilter(reduced, 5, 38, 38)
    softened = cv2.resize(softened, (roi_w, roi_h), interpolation=cv2.INTER_LINEAR)

    lab = cv2.cvtColor(softened, cv2.COLOR_BGR2LAB)
    luminance, channel_a, channel_b = cv2.split(lab)
    luminance = np.clip(luminance.astype(np.float32) + 3.0 * strength, 0, 255).astype(np.uint8)
    brightened = cv2.cvtColor(
        cv2.merge((luminance, channel_a, channel_b)), cv2.COLOR_LAB2BGR
    )
    result = (
        roi.astype(np.float32) * (1 - alpha) + brightened.astype(np.float32) * alpha
    ).clip(0, 255).astype(np.uint8)

    # Heuristic smile-region whitening; this is not semantic teeth segmentation.
    if not smile_cascade.empty():
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        lower_y = int(roi_h * .48)
        smiles = smile_cascade.detectMultiScale(
            gray[lower_y:], scaleFactor=1.15, minNeighbors=18,
            minSize=(max(24, int(roi_w * .16)), max(10, int(roi_h * .035))),
        )
        if len(smiles):
            sx, sy, sw, sh = max(smiles, key=lambda item: item[2] * item[3])
            sy += lower_y
            teeth_roi = result[sy:sy + sh, sx:sx + sw]
            hsv = cv2.cvtColor(teeth_roi, cv2.COLOR_BGR2HSV)
            tooth_mask = cv2.inRange(
                hsv, np.array([0, 0, 145], np.uint8),
                np.array([179, 105, 255], np.uint8),
            )
            tooth_mask = cv2.morphologyEx(
                tooth_mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)
            )
            tooth_alpha = feather(tooth_mask, 1.2)[:, :, None] * (0.42 * strength)
            whiter = teeth_roi.astype(np.float32).copy()
            whiter[:, :, 2] = np.clip(whiter[:, :, 2] + 15 * strength, 0, 255)
            whiter[:, :, 1] = np.clip(whiter[:, :, 1] + 5 * strength, 0, 255)
            result[sy:sy + sh, sx:sx + sw] = (
                teeth_roi.astype(np.float32) * (1 - tooth_alpha)
                + whiter * tooth_alpha
            ).clip(0, 255).astype(np.uint8)

    frame[y1:y2, x1:x2] = result
    return frame


def process_video(input_path: Path, output_path: Path, strength: float, detect_every: int) -> None:
    capture = cv2.VideoCapture(str(input_path))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open input video: {input_path}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0 or frame_count <= 0:
        capture.release()
        raise RuntimeError("Input video has invalid dimensions or no frames")

    face_detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml"
    )
    smile_detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_smile.xml"
    )
    if face_detector.empty():
        capture.release()
        raise RuntimeError("OpenCV frontal-face cascade is unavailable")

    temporary = output_path.with_name(output_path.stem + ".video_only.mp4")
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "19", "-pix_fmt", "yuv420p", str(temporary),
    ]
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    face_box = None
    frame_index = 0
    started = time.monotonic()
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if face_box is None or frame_index % detect_every == 0:
                scale = 3
                small = cv2.resize(
                    frame, (max(1, width // scale), max(1, height // scale)),
                    interpolation=cv2.INTER_AREA,
                )
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                faces = face_detector.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(45, 45)
                )
                if len(faces):
                    candidate = max(faces, key=lambda item: item[2] * item[3])
                    candidate = tuple(int(value * scale) for value in candidate)
                    if face_box is None:
                        face_box = candidate
                    else:
                        face_box = tuple(
                            int(.55 * old + .45 * new)
                            for old, new in zip(face_box, candidate)
                        )
            frame = process_frame(frame, face_box, smile_detector, strength)
            assert encoder.stdin is not None
            encoder.stdin.write(frame.tobytes())
            frame_index += 1
            if frame_index % 300 == 0:
                print(f"Processed {frame_index}/{frame_count} frames", flush=True)
    finally:
        capture.release()
        if encoder.stdin:
            encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError("FFmpeg video encoding failed")

    # Preserve original audio and metadata; re-encode audio to AAC for broad compatibility.
    mux = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(temporary),
        "-i", str(input_path), "-map", "0:v:0", "-map", "1:a?",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-map_metadata", "1", "-shortest", str(output_path),
    ]
    try:
        subprocess.run(mux, check=True)
    finally:
        temporary.unlink(missing_ok=True)
    elapsed = time.monotonic() - started
    print(f"Output: {output_path} | frames={frame_index} | elapsed={elapsed:.1f}s")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--strength", type=float, default=1.0)
    parser.add_argument("--detect-every", type=int, default=12)
    args = parser.parse_args()
    if not 0 <= args.strength <= 1.5:
        parser.error("--strength must be between 0 and 1.5")
    if args.detect_every < 1:
        parser.error("--detect-every must be at least 1")
    if not args.input.is_file():
        parser.error(f"Input file does not exist: {args.input}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    process_video(args.input, args.output, args.strength, args.detect_every)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

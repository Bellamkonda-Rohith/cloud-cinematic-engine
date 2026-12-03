#!/usr/bin/env python3
"""Validate that the output MP4 plays cleanly and contains real moving 3D frames (not static)."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate MP4 playback metadata and inter-frame motion.")
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--render-cfg", type=Path, default=Path("config/render.json"))
    parser.add_argument("--profile", type=str, default="PREVIEW")
    parser.add_argument("--out", type=Path, default=Path("output/validation_report.json"))
    args = parser.parse_args()

    if not args.video.exists():
        raise FileNotFoundError(f"Missing video: {args.video}")
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        raise RuntimeError("ffprobe and ffmpeg are required for MP4 validation.")

    cfg = json.loads(args.render_cfg.read_text(encoding="utf-8"))
    prof = cfg["profiles"][args.profile]
    exp_w, exp_h, exp_fps, exp_dur = int(prof["width"]), int(prof["height"]), int(prof["fps"]), float(prof["duration_sec"])

    probe_raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(args.video)],
        text=True,
    )
    probe = json.loads(probe_raw)
    v = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise RuntimeError("No video stream found in MP4.")

    w = int(v["width"])
    h = int(v["height"])
    dur = float(probe["format"]["duration"])
    nb_frames = int(v.get("nb_frames") or round(dur * exp_fps))

    # Extract 6 evenly spaced frames across the MP4 and measure pixel difference to verify real animation
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-i", str(args.video),
                "-vf", f"fps={max(1.0, 6.0 / max(1.0, dur))}",
                str(Path(tmp) / "sample_%03d.png"),
            ],
            check=True,
        )
        samples = sorted(Path(tmp).glob("sample_*.png"))
        if len(samples) < 2:
            raise RuntimeError("Could not extract multiple sample frames for motion check.")

        diffs: list[float] = []
        prev_arr = np.asarray(Image.open(samples[0]).convert("RGB"), dtype=np.float32)
        for sp in samples[1:]:
            cur_arr = np.asarray(Image.open(sp).convert("RGB"), dtype=np.float32)
            mad = float(np.mean(np.abs(cur_arr - prev_arr)))
            diffs.append(round(mad, 3))
            prev_arr = cur_arr

    mean_mad = round(float(np.mean(diffs)), 3)
    is_animated = mean_mad > 0.35 and min(diffs) > 0.05

    report = {
        "video": str(args.video),
        "size_bytes": args.video.stat().st_size,
        "resolution": f"{w}x{h}",
        "expected_resolution": f"{exp_w}x{exp_h}",
        "duration_sec": round(dur, 2),
        "expected_duration_sec": exp_dur,
        "frame_count": nb_frames,
        "sample_frame_mad_diffs": diffs,
        "mean_motion_mad": mean_mad,
        "is_real_animated_video": is_animated,
        "passed": (w == exp_w and h == exp_h and abs(dur - exp_dur) < 0.8 and is_animated),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

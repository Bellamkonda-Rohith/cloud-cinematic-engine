#!/usr/bin/env python3
"""Assemble rendered PNG frames into H.264 MP4 using FFmpeg."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble PNG frames into MP4 with FFmpeg.")
    parser.add_argument("--render-cfg", type=Path, default=Path("config/render.json"))
    parser.add_argument("--profile", type=str, default="PREVIEW")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH.")

    cfg = json.loads(args.render_cfg.read_text(encoding="utf-8"))
    prof = cfg["profiles"][args.profile]
    fps = int(prof["fps"])
    expected_frames = fps * int(prof["duration_sec"])
    frames_dir = Path(cfg["frames_dir"])
    out_mp4 = args.out or Path(prof["output_mp4"])
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    missing = [f for f in range(1, expected_frames + 1) if not (frames_dir / f"frame_{f:04d}.png").exists()]
    if missing:
        raise FileNotFoundError(f"Missing {len(missing)} frames (first few: {missing[:5]}).")

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%04d.png"),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    print(f"$ {' '.join(cmd)}")
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        raise RuntimeError(f"FFmpeg assembly failed with exit code {rc}")
    print(f"Assembled MP4: {out_mp4} ({out_mp4.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

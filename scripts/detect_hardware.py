#!/usr/bin/env python3
"""Detect CPU, RAM, GPU, Blender, and FFmpeg capabilities for cloud/CPU fallback."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return p.returncode, (p.stdout or p.stderr).strip()
    except Exception as exc:
        return 1, str(exc)


def find_blender_binary() -> str | None:
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    local_dir = Path("blender_install")
    if local_dir.exists():
        for exe in local_dir.rglob("blender"):
            if exe.is_file() and os.access(exe, os.X_OK):
                return str(exe.resolve())
    return None


def detect_hardware() -> dict[str, Any]:
    cpu_count = os.cpu_count() or 1
    ram_gb = 0.0
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                ram_gb = round(kb / (1024 * 1024), 2)
                break

    gpu_name = None
    gpu_vram_mb = 0
    has_gpu = False
    rc, smi_out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if rc == 0 and smi_out:
        first = smi_out.splitlines()[0].split(",")
        if len(first) >= 2:
            has_gpu = True
            gpu_name = first[0].strip()
            try:
                gpu_vram_mb = int(float(first[1].strip()))
            except ValueError:
                gpu_vram_mb = 0

    blender_bin = find_blender_binary()
    blender_ver = None
    if blender_bin:
        rc_b, out_b = _run([blender_bin, "--version"])
        if rc_b == 0 and out_b:
            blender_ver = out_b.splitlines()[0]

    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    xvfb_bin = shutil.which("xvfb-run")
    has_display = bool(os.environ.get("DISPLAY"))

    if has_gpu and not has_display:
        recommended_engine = "CYCLES"
        mode = "gpu_cycles_cuda"
    elif has_gpu:
        recommended_engine = "BLENDER_EEVEE"
        mode = "gpu_eevee"
    elif xvfb_bin or has_display:
        recommended_engine = "BLENDER_EEVEE"
        mode = "cpu_eevee_xvfb"
    else:
        recommended_engine = "CYCLES"
        mode = "cpu_cycles_fallback"

    return {
        "os": platform.system(),
        "arch": platform.machine(),
        "cpu_cores": cpu_count,
        "ram_gb": ram_gb,
        "has_gpu": has_gpu,
        "gpu_name": gpu_name,
        "gpu_vram_mb": gpu_vram_mb,
        "blender_bin": blender_bin,
        "blender_version": blender_ver,
        "ffmpeg_bin": ffmpeg_bin,
        "ffprobe_bin": ffprobe_bin,
        "xvfb_bin": xvfb_bin,
        "has_display": has_display,
        "recommended_engine": recommended_engine,
        "execution_mode": mode,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect cloud/local hardware for Blender rendering.")
    parser.add_argument("--out", type=Path, default=Path("output/hardware_report.json"))
    args = parser.parse_args()

    info = detect_hardware()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()

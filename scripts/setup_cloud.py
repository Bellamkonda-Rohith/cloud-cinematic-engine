#!/usr/bin/env python3
"""Install Blender (Linux x64) and verify FFmpeg/Xvfb dependencies in cloud environments."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path


BLENDER_VERSION = "4.0.2"
BLENDER_URL = f"https://download.blender.org/release/Blender4.0/blender-{BLENDER_VERSION}-linux-x64.tar.xz"


def _run(cmd: list[str], check: bool = True) -> int:
    print(f"$ {' '.join(cmd)}")
    p = subprocess.run(cmd)
    if check and p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd)}")
    return p.returncode


def install_linux_deps() -> None:
    if platform.system() != "Linux":
        print("Non-Linux OS detected; skipping apt-get system package installation.")
        return

    needed = []
    if not shutil.which("ffmpeg"):
        needed.append("ffmpeg")
    if not shutil.which("xvfb-run"):
        needed.append("xvfb")
    for lib in ("libgl1", "libxi6", "libxrender1", "libxkbcommon0", "libsm6", "libice6", "libxxf86vm1"):
        needed.append(lib)

    if needed:
        prefix = ["sudo"] if os.geteuid() != 0 and shutil.which("sudo") else []
        _run(prefix + ["apt-get", "update", "-qq"], check=False)
        _run(prefix + ["apt-get", "install", "-y", "--no-install-recommends", *needed], check=False)


def install_blender(install_dir: Path) -> Path:
    existing = shutil.which("blender")
    if existing:
        print(f"Found system blender: {existing}")
        return Path(existing)

    for exe in install_dir.rglob("blender"):
        if exe.is_file() and os.access(exe, os.X_OK):
            print(f"Found cached blender: {exe}")
            return exe

    if platform.system() != "Linux":
        raise RuntimeError("Automatic Blender download targets Linux cloud runners (Kaggle/Colab/GitHub Actions).")

    install_dir.mkdir(parents=True, exist_ok=True)
    archive = install_dir / f"blender-{BLENDER_VERSION}-linux-x64.tar.xz"
    print(f"Downloading Blender {BLENDER_VERSION} from {BLENDER_URL} ...")
    urllib.request.urlretrieve(BLENDER_URL, archive)
    print("Extracting Blender archive...")
    with tarfile.open(archive, "r:xz") as tf:
        tf.extractall(install_dir)
    archive.unlink(missing_ok=True)

    for exe in install_dir.rglob("blender"):
        if exe.is_file() and os.access(exe, os.X_OK):
            print(f"Installed Blender at {exe}")
            return exe
    raise FileNotFoundError("Blender binary not found after extraction.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud environment setup for Blender + FFmpeg.")
    parser.add_argument("--install-dir", type=Path, default=Path("blender_install"))
    args = parser.parse_args()

    install_linux_deps()
    blender_exe = install_blender(args.install_dir)
    _run([str(blender_exe), "--version"])
    if shutil.which("ffmpeg"):
        _run(["ffmpeg", "-version"], check=False)


if __name__ == "__main__":
    main()

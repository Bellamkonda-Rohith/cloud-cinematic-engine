#!/usr/bin/env python3
"""Cloud setup: install Blender/FFmpeg, download Poly Haven CC0 HDRI & PBR textures, and generate alpha leaf map."""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path
from typing import Any

BLENDER_VERSION = "4.0.2"
BLENDER_URL = f"https://download.blender.org/release/Blender4.0/blender-{BLENDER_VERSION}-linux-x64.tar.xz"
USER_AGENT = "cloud-cinematic-engine/2.0"


def _run(cmd: list[str], check: bool = True) -> int:
    print(f"$ {' '.join(cmd)}")
    p = subprocess.run(cmd)
    if check and p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd)}")
    return p.returncode


def _http_get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_file(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1024:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def install_linux_deps() -> None:
    if platform.system() != "Linux":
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
        return Path(existing)
    for exe in install_dir.rglob("blender"):
        if exe.is_file() and os.access(exe, os.X_OK):
            return exe
    if platform.system() != "Linux":
        raise RuntimeError("Automatic Blender download targets Linux cloud runners.")
    install_dir.mkdir(parents=True, exist_ok=True)
    archive = install_dir / f"blender-{BLENDER_VERSION}-linux-x64.tar.xz"
    print(f"Downloading Blender {BLENDER_VERSION}...")
    _download_file(BLENDER_URL, archive)
    with tarfile.open(archive, "r:xz") as tf:
        tf.extractall(install_dir)
    archive.unlink(missing_ok=True)
    for exe in install_dir.rglob("blender"):
        if exe.is_file() and os.access(exe, os.X_OK):
            return exe
    raise FileNotFoundError("Blender binary not found after extraction.")


def generate_alpha_leaf_texture(out_path: Path) -> None:
    """Generate a 512x512 RGBA leaf-cluster texture with veins & organic alpha mask using Pillow."""
    from PIL import Image, ImageDraw

    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 512, 512
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Draw 3 overlapping tropical/ivy leaves on one card for rich foliage density
    leaves = [
        (256, 260, 125, 220, 0.0, (68, 118, 42)),
        (165, 305, 88, 155, -0.45, (58, 102, 36)),
        (345, 305, 88, 155, 0.45, (82, 128, 46)),
    ]
    for cx, cy, rx, ry, angle, base_rgb in leaves:
        pts = []
        steps = 48
        ca, sa = math.cos(angle), math.sin(angle)
        for i in range(steps):
            t = (i / steps) * math.tau
            # Pointed leaf silhouette with subtle serration
            serr = 1.0 + 0.045 * math.sin(t * 14.0)
            lx = math.sin(t) * rx * (0.75 + 0.25 * math.cos(t)) * serr
            ly = -math.cos(t) * ry
            px = cx + lx * ca - ly * sa
            py = cy + lx * sa + ly * ca
            pts.append((px, py))
        draw.polygon(pts, fill=(*base_rgb, 255))
        # Central midrib & lateral veins
        tip_x = cx + (ry * 0.88) * sa
        tip_y = cy - (ry * 0.88) * ca
        base_x = cx - (ry * 0.92) * sa
        base_y = cy + (ry * 0.92) * ca
        vein_col = (min(255, base_rgb[0] + 28), min(255, base_rgb[1] + 34), min(255, base_rgb[2] + 12), 255)
        draw.line([(base_x, base_y), (tip_x, tip_y)], fill=vein_col, width=4)
        for v in range(1, 6):
            frac = v / 6.0
            mx = base_x + (tip_x - base_x) * frac
            my = base_y + (tip_y - base_y) * frac
            span = rx * 0.55 * math.sin(frac * math.pi)
            for sgn in (-1, 1):
                vx = mx + sgn * span * ca + (span * 0.45) * sa
                vy = my + sgn * span * sa - (span * 0.45) * ca
                draw.line([(mx, my), (vx, vy)], fill=vein_col, width=2)

    img.save(out_path, format="PNG")
    print(f"Generated alpha-masked leaf texture -> {out_path}")


def download_polyhaven_assets(assets_dir: Path, manifest_path: Path) -> None:
    """Download CC0 overcast HDRI and PBR texture sets from Poly Haven API."""
    dl_dir = assets_dir / "downloaded"
    dl_dir.mkdir(parents=True, exist_ok=True)
    recorded: list[dict[str, Any]] = []

    # 1. Overcast HDRI (2K)
    try:
        hdris = _http_get_json("https://api.polyhaven.com/assets?t=hdris&c=overcast")
        hdri_id = "kloofendal_48d_partly_cloudy_puresky" if "kloofendal_48d_partly_cloudy_puresky" in hdris else next(iter(hdris.keys()))
        files = _http_get_json(f"https://api.polyhaven.com/files/{hdri_id}")
        hdr_info = files["hdri"].get("2k") or files["hdri"].get("1k")
        hdr_url = (hdr_info.get("hdr") or hdr_info.get("exr"))["url"]
        ext = ".hdr" if "hdr" in hdr_info else ".exr"
        dest = dl_dir / f"sky_overcast{ext}"
        print(f"Downloading CC0 HDRI ({hdri_id}): {hdr_url}")
        _download_file(hdr_url, dest)
        recorded.append({"id": hdri_id, "role": "overcast_hdri", "url": hdr_url, "local_path": str(dest), "license": "CC0 1.0 (Poly Haven)"})
    except Exception as exc:
        print(f"Warning: HDRI download skipped ({exc}); procedural sky fallback will remain available.")

    # 2. PBR Texture Sets (1K Color/Diffuse, Roughness, Normal)
    try:
        all_tex = _http_get_json("https://api.polyhaven.com/assets?t=textures")
        tex_keys = list(all_tex.keys())
        targets = {
            "concrete": ("concrete_wall_006", "concrete"),
            "rust": ("rusty_metal_02", "rust"),
            "asphalt": ("asphalt_02", "asphalt"),
            "bark": ("bark_brown_02", "bark"),
        }
        for role, (preferred, keyword) in targets.items():
            tid = preferred if preferred in all_tex else next((k for k in tex_keys if keyword in k), None)
            if not tid:
                continue
            files = _http_get_json(f"https://api.polyhaven.com/files/{tid}")
            role_dir = dl_dir / role
            role_dir.mkdir(parents=True, exist_ok=True)
            map_urls = {}
            for map_key, out_name in (("Diffuse", "color"), ("Rough", "roughness"), ("nor_gl", "normal")):
                if map_key in files:
                    res_block = files[map_key].get("1k") or files[map_key].get("2k")
                    if res_block:
                        fmt = "jpg" if "jpg" in res_block else next(iter(res_block.keys()))
                        url = res_block[fmt]["url"]
                        dest = role_dir / f"{out_name}.{fmt}"
                        _download_file(url, dest)
                        map_urls[out_name] = url
            print(f"Downloaded CC0 PBR '{role}' ({tid}): {list(map_urls.keys())}")
            recorded.append({"id": tid, "role": f"pbr_{role}", "maps": map_urls, "license": "CC0 1.0 (Poly Haven)"})
    except Exception as exc:
        print(f"Warning: PBR texture download skipped ({exc}); procedural shaders will remain active.")

    # 3. Alpha-masked leaf PNG
    leaf_png = dl_dir / "leaf_alpha.png"
    generate_alpha_leaf_texture(leaf_png)
    recorded.append({"id": "proc_leaf_alpha_512", "role": "alpha_leaf_card", "local_path": str(leaf_png), "license": "CC0 1.0 (Generated)"})

    manifest = {
        "project": "CLOUD CINEMATIC ENGINE - THE LOST CIVILIZATION 2099",
        "license_policy": "100% CC0 / Original Procedural",
        "assets": recorded,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud environment setup for Blender + FFmpeg + CC0 assets.")
    parser.add_argument("--install-dir", type=Path, default=Path("blender_install"))
    parser.add_argument("--assets-dir", type=Path, default=Path("assets"))
    parser.add_argument("--skip-assets", action="store_true")
    args = parser.parse_args()

    install_linux_deps()
    blender_exe = install_blender(args.install_dir)
    _run([str(blender_exe), "--version"])
    if shutil.which("ffmpeg"):
        _run(["ffmpeg", "-version"], check=False)
    if not args.skip_assets:
        download_polyhaven_assets(args.assets_dir, args.assets_dir / "asset_manifest.json")


if __name__ == "__main__":
    main()

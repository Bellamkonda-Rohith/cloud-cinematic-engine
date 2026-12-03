#!/usr/bin/env python3
"""Batch frame renderer with checkpoints, failed-frame retries, resume, and CPU/GPU fallback."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from detect_hardware import detect_hardware  # noqa: E402


def _build_blender_cmd(blender_bin: str, hw: dict[str, Any], engine: str, args_list: list[str]) -> tuple[list[str], dict[str, str]]:
    env = os.environ.copy()
    cmd = [blender_bin]
    if engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") and not hw["has_gpu"] and not hw["has_display"] and hw["xvfb_bin"]:
        env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
        cmd = [hw["xvfb-run"] if "xvfb-run" in hw else hw["xvfb_bin"], "-a", "-s", "-screen 0 1280x720x24", blender_bin]
    cmd.extend(["-b", *args_list])
    return cmd, env


def _load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"completed_frames": [], "failed_frames": [], "profile": None, "engine": None}


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _render_batch(
    blender_bin: str,
    blend_file: Path,
    frames_dir: Path,
    start_f: int,
    end_f: int,
    hw: dict[str, Any],
    engine: str,
) -> int:
    pattern = str((frames_dir / "frame_####").resolve())
    args_list = [
        str(blend_file.resolve()),
        "-E", engine,
        "-o", pattern,
        "-F", "PNG",
        "-s", str(start_f),
        "-e", str(end_f),
        "-a",
    ]
    cmd, env = _build_blender_cmd(blender_bin, hw, engine, args_list)
    print(f"Rendering batch [{start_f}..{end_f}] with engine={engine} ...")
    p = subprocess.run(cmd, env=env)
    return p.returncode


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Blender frames in checkpointed batches.")
    parser.add_argument("--scene-cfg", type=Path, default=Path("config/scene.json"))
    parser.add_argument("--render-cfg", type=Path, default=Path("config/render.json"))
    parser.add_argument("--profile", type=str, default="PREVIEW")
    parser.add_argument("--start-frame", type=int, default=1)
    parser.add_argument("--end-frame", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--engine", type=str, default=None)
    args = parser.parse_args()

    render_cfg = json.loads(args.render_cfg.read_text(encoding="utf-8"))
    prof = render_cfg["profiles"][args.profile]
    total_frames = int(prof["fps"]) * int(prof["duration_sec"])
    start_f = max(1, args.start_frame)
    end_f = min(total_frames, args.end_frame or total_frames)
    batch_size = max(1, int(prof["batch_size"]))
    retries = int(render_cfg.get("retry_attempts", 2))

    frames_dir = Path(render_cfg["frames_dir"])
    frames_dir.mkdir(parents=True, exist_ok=True)
    blend_file = Path(render_cfg["blend_file"])
    state_path = Path(render_cfg["checkpoint_file"])

    hw = detect_hardware()
    blender_bin = hw["blender_bin"]
    if not blender_bin:
        raise RuntimeError("Blender binary not found. Run scripts/setup_cloud.py first.")

    engine = args.engine or hw["recommended_engine"]

    # Step 1: Generate .blend scene if missing or not resuming
    if not blend_file.exists() or not args.resume:
        gen_cmd, gen_env = _build_blender_cmd(
            blender_bin,
            hw,
            engine,
            [
                "-P", "blender/generate_city.py",
                "--",
                "--scene", str(args.scene_cfg),
                "--render", str(args.render_cfg),
                "--profile", args.profile,
                "--engine", engine,
                "--out", str(blend_file),
            ],
        )
        print(f"Generating procedural 3D scene -> {blend_file}")
        rc = subprocess.run(gen_cmd, env=gen_env).returncode
        if rc != 0 and engine != "CYCLES":
            print("Eevee scene init failed in headless environment; falling back to CYCLES CPU...")
            engine = "CYCLES"
            gen_cmd, gen_env = _build_blender_cmd(
                blender_bin,
                hw,
                engine,
                [
                    "-P", "blender/generate_city.py",
                    "--",
                    "--scene", str(args.scene_cfg),
                    "--render", str(args.render_cfg),
                    "--profile", args.profile,
                    "--engine", "CYCLES",
                    "--out", str(blend_file),
                ],
            )
            if subprocess.run(gen_cmd, env=gen_env).returncode != 0:
                raise RuntimeError("Scene generation failed in both Eevee and Cycles.")
        elif rc != 0:
            raise RuntimeError("Scene generation failed.")

    state = _load_state(state_path) if args.resume else {"completed_frames": [], "failed_frames": [], "profile": args.profile, "engine": engine}
    completed = set(state.get("completed_frames", []))

    # Also treat existing non-empty PNGs on disk as completed when --resume is set
    if args.resume:
        for f in range(start_f, end_f + 1):
            fp = frames_dir / f"frame_{f:04d}.png"
            if fp.exists() and fp.stat().st_size > 1000:
                completed.add(f)

    t_start = time.time()
    pending = [f for f in range(start_f, end_f + 1) if f not in completed]
    print(f"Profile={args.profile} | Total target frames={end_f - start_f + 1} | Pending={len(pending)} | Engine={engine}")

    idx = 0
    while idx < len(pending):
        # Group contiguous pending frames up to batch_size
        b_start = pending[idx]
        b_end = b_start
        while (idx + 1) < len(pending) and pending[idx + 1] == b_end + 1 and (b_end - b_start + 1) < batch_size:
            idx += 1
            b_end = pending[idx]
        idx += 1

        rc = _render_batch(blender_bin, blend_file, frames_dir, b_start, b_end, hw, engine)
        if rc != 0 and engine != "CYCLES":
            print(f"Batch [{b_start}..{b_end}] failed with {engine}; retrying batch on CYCLES CPU...")
            engine = "CYCLES"
            rc = _render_batch(blender_bin, blend_file, frames_dir, b_start, b_end, hw, engine)

        # Verify every frame in batch; retry missing frames individually
        for f in range(b_start, b_end + 1):
            fp = frames_dir / f"frame_{f:04d}.png"
            ok = fp.exists() and fp.stat().st_size > 1000
            attempt = 0
            while not ok and attempt < retries:
                attempt += 1
                print(f"Retrying missing frame {f} (attempt {attempt}/{retries})...")
                _render_batch(blender_bin, blend_file, frames_dir, f, f, hw, engine)
                ok = fp.exists() and fp.stat().st_size > 1000
            if ok:
                completed.add(f)
            else:
                state.setdefault("failed_frames", []).append(f)

        state["completed_frames"] = sorted(completed)
        state["profile"] = args.profile
        state["engine"] = engine
        _save_state(state_path, state)
        pct = round(100.0 * len(completed) / max(1, (end_f - start_f + 1)), 1)
        print(f"Progress: {len(completed)}/{end_f - start_f + 1} frames ({pct}%) elapsed={time.time()-t_start:.1f}s")

    if state.get("failed_frames"):
        raise RuntimeError(f"Some frames failed after retries: {state['failed_frames']}")
    print(f"All frames [{start_f}..{end_f}] rendered successfully.")


if __name__ == "__main__":
    main()

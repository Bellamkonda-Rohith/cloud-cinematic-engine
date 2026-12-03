# CLOUD CINEMATIC ENGINE

Procedural 3D cinematic video generation engine built with **Python**, **Blender Python API (Eevee + Cycles CPU fallback)**, **FFmpeg**, **GitHub Actions**, **Kaggle Notebooks**, and **Google Colab**.

First cinematic project: **THE LOST CIVILIZATION — 2099** — an abandoned futuristic city reclaimed by jungle vegetation, hanging vines, suspended skybridges, drifting volumetric fog, overcast lighting, and flying birds.

## Hardware-Safe Design
Your local laptop (`4 GB RAM`, no dedicated GPU) is used **only** for editing code, configuring JSON, pushing to GitHub, and downloading finished MP4s. All Blender 3D scene generation, frame rendering, and FFmpeg assembly run remotely in the cloud.

## Project Structure
- `blender/` — Modular procedural 3D generators (`generate_city.py`, `buildings.py`, `vegetation.py`, `vines.py`, `bridges.py`, `atmosphere.py`, `lighting.py`, `camera.py`, `animation.py`)
- `config/` — `scene.json` (city layout, shots, atmosphere) and `render.json` (`PREVIEW`, `STANDARD`, `FINAL` profiles)
- `scripts/` — `setup_cloud.py`, `detect_hardware.py`, `render_frames.py` (checkpointed batch renderer with retry & resume), `assemble_video.py`, `validate_output.py`
- `notebooks/` — `kaggle_renderer.ipynb` (primary) and `colab_renderer.ipynb` (backup)
- `.github/workflows/` — `test.yml` (`pytest` CI) and `render.yml` (cloud preview/production render)
- `assets/asset_manifest.json` — 100% original procedural asset & license manifest

## Render Profiles (`config/render.json`)
- **PREVIEW:** `640×360`, `12 FPS`, `5 seconds` (`60` frames)
- **STANDARD:** `1280×720`, `15 FPS`, `10 seconds` (`150` frames)
- **FINAL:** `1920×1080`, `24 FPS`, configurable duration (`30s` default)

## Cloud Workflow (Kaggle — Primary)
1. Push your repository to GitHub.
2. Open [notebooks/kaggle_renderer.ipynb](notebooks/kaggle_renderer.ipynb) in Kaggle and enable a free GPU (`T4 x2` or `P100`) if available (CPU fallback is automatic).
3. Set `REPO_URL` and `PROFILE` (`PREVIEW`, `STANDARD`, or `FINAL`) in Cell 1 and **Run All**.
4. The notebook clones the repo, installs Blender `4.0.2` + `ffmpeg`, detects hardware, generates `output/lost_civilization_2099.blend`, renders frames in checkpointed batches (`--resume`), assembles the H.264 MP4, and runs `validate_output.py` to confirm real motion across frames.
5. Download the finished MP4 from Kaggle's **Output** tab (`/kaggle/working/lost_civilization_2099_<profile>.mp4`).

## Google Colab Alternative
Open [notebooks/colab_renderer.ipynb](notebooks/colab_renderer.ipynb) in Google Colab, select GPU or CPU runtime, set `REPO_URL` and `PROFILE`, and run all cells — the final cell automatically triggers a browser download of the finished MP4.

## GitHub Actions (Automated Testing & Preview)
- `test.yml` runs `pytest` on every push.
- `render.yml` can be triggered manually via **Actions -> Cloud Preview & Production Render** (`workflow_dispatch`) to render and validate any profile and upload the MP4 as a downloadable workflow artifact.

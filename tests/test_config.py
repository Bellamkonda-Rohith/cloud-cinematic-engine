"""Configuration & notebook integrity tests."""

import json
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parent.parent


def test_scene_config_schema():
    cfg = json.loads((ROOT / "config" / "scene.json").read_text(encoding="utf-8"))
    assert cfg["title"] == "THE LOST CIVILIZATION — 2099"
    assert cfg["city"]["grid_x"] >= 5
    assert cfg["city"]["grid_y"] >= 5
    assert 0.0 < cfg["city"]["ruin_ratio"] <= 1.0
    total_w = sum(s["weight"] for s in cfg["shots"])
    assert abs(total_w - 1.0) < 1e-6


def test_render_profiles():
    cfg = json.loads((ROOT / "config" / "render.json").read_text(encoding="utf-8"))
    for name in ("PREVIEW", "STANDARD", "FINAL"):
        p = cfg["profiles"][name]
        assert p["width"] > 0 and p["height"] > 0
        assert p["fps"] >= 12
        assert p["duration_sec"] >= 5
        assert p["batch_size"] >= 1
    assert cfg["profiles"]["PREVIEW"]["width"] == 640
    assert cfg["profiles"]["PREVIEW"]["height"] == 360
    assert cfg["profiles"]["PREVIEW"]["fps"] == 12


def test_notebooks_valid_json():
    for nb_name in ("kaggle_renderer.ipynb", "colab_renderer.ipynb"):
        nb = nbformat.read(ROOT / "notebooks" / nb_name, as_version=4)
        assert len(nb.cells) >= 4

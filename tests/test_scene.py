"""Syntax, manifest, and hardware detection tests."""

import ast
import json
from pathlib import Path

from scripts.detect_hardware import detect_hardware

ROOT = Path(__file__).resolve().parent.parent


def test_blender_scripts_parse_cleanly():
    blender_files = list((ROOT / "blender").glob("*.py"))
    assert len(blender_files) == 9
    for bf in blender_files:
        ast.parse(bf.read_text(encoding="utf-8"), filename=str(bf))


def test_asset_manifest_documented():
    manifest = json.loads((ROOT / "assets" / "asset_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["assets"]) >= 5
    for asset in manifest["assets"]:
        assert "license" in asset and asset["license"]


def test_hardware_detection_returns_valid_mode():
    hw = detect_hardware()
    assert hw["cpu_cores"] >= 1
    assert hw["recommended_engine"] in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES")

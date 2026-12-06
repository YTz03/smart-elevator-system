"""Tests for 006-gui static serving, offline/no-CDN compliance, API wiring, and isolation."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from fastapi.testclient import TestClient

from smart_elevator.gui import STATIC_DIR, create_gui_app

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_CONFIG_PATH = REPO_ROOT / "data" / "example.config.json"


def test_gui_routes_static_assets_and_zero_cdn_dependencies() -> None:
    """GET / and /static/* serve local 3D dashboard assets with zero external CDN URLs."""
    assert STATIC_DIR.is_dir()
    client = TestClient(create_gui_app())

    r_root = client.get("/")
    assert r_root.status_code == 200
    html = r_root.text
    assert "Smart Elevator" in html
    assert "/static/styles.css" in html
    assert "/static/renderer3d.js" in html
    assert "/static/app.js" in html
    assert "http://" not in html and "https://" not in html

    for asset in ("styles.css", "renderer3d.js", "app.js"):
        r_asset = client.get(f"/static/{asset}")
        assert r_asset.status_code == 200
        assert len(r_asset.text) > 100
        if asset == "styles.css":
            assert "http://" not in r_asset.text and "https://" not in r_asset.text


def test_gui_app_preserves_api_docs_simulation_and_replay() -> None:
    """Unified GUI app preserves all 005-api endpoints and Swagger /docs."""
    client = TestClient(create_gui_app())

    assert client.get("/api/health").status_code == 200
    assert client.get("/docs").status_code == 200

    presets = client.get("/api/presets").json()["presets"]
    assert presets[0]["id"] == "ariel_tower"
    ariel_cfg = presets[0]["config"]

    algos = client.get("/api/algorithms").json()
    assert algos["default_algorithm"] == "smart_dd"

    sim_resp = client.post(
        "/api/simulate",
        json={
            "config": ariel_cfg,
            "algorithms": ["fcfs", "scan", "smart_dd"],
            "generator_options": {"num_requests": 15, "duration_s": 25.0},
        },
    )
    assert sim_resp.status_code == 200
    sim_data = sim_resp.json()
    assert [r["key"] for r in sim_data["results"]] == ["fcfs", "scan", "smart_dd"]

    # Replay the Smart DD output_csv back through /api/replay
    replay_resp = client.post(
        "/api/replay",
        json={
            "config": json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")),
            "output_csv": sim_data["results"][2]["output_csv"],
        },
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["metrics"]["completed_count"] == 15


def test_core_and_api_packages_have_zero_gui_imports() -> None:
    """contract/, generator/, simulator/, allocator/, and api/ must never import gui."""
    for pkg in ("contract", "generator", "simulator", "allocator", "api"):
        pkg_dir = REPO_ROOT / "src" / "smart_elevator" / pkg
        for py_file in pkg_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                else:
                    continue
                for name in names:
                    assert not name.startswith("smart_elevator.gui"), (
                        f"{py_file} must not import {name}"
                    )

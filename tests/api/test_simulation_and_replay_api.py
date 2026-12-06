"""Tests for meta, generation, local+remote /api/simulate, /api/replay, and isolation."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from fastapi.testclient import TestClient

from smart_elevator.allocator import run_benchmark
from smart_elevator.api import RemoteAllocatorClient, create_app
from smart_elevator.contract import parse_simulation_config
from smart_elevator.generator import GeneratorOptions, generate_requests

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_CONFIG_PATH = REPO_ROOT / "data" / "example.config.json"


def _ariel_dict() -> dict:
    return json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))


def test_meta_catalogs_validate_and_generate_requests() -> None:
    """Health, algorithm catalog, Ariel Tower preset, config validation, and generator work."""
    client = TestClient(create_app())

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["default_algorithm"] == "smart_dd"

    r_algos = client.get("/api/algorithms")
    assert r_algos.status_code == 200
    algo_data = r_algos.json()
    assert algo_data["default_algorithm"] == "smart_dd"
    keys = [a["key"] for a in algo_data["algorithms"]]
    assert keys[:3] == ["fcfs", "scan", "smart_dd"]
    defaults = [a["key"] for a in algo_data["algorithms"] if a["is_default"]]
    assert defaults == ["smart_dd"]

    r_presets = client.get("/api/presets")
    assert r_presets.status_code == 200
    presets = r_presets.json()["presets"]
    assert len(presets) == 1
    assert presets[0]["id"] == "ariel_tower"
    assert presets[0]["name"] == "Ariel Tower"

    # Config validation (valid & invalid)
    r_val_ok = client.post("/api/validate-config", json=_ariel_dict())
    assert r_val_ok.status_code == 200
    assert r_val_ok.json()["elevator_count"] == 2

    bad_cfg = _ariel_dict()
    bad_cfg["unexpected"] = 123
    r_val_bad = client.post("/api/validate-config", json=bad_cfg)
    assert r_val_bad.status_code == 422
    assert r_val_bad.json()["error"]["code"] == "CONTRACT_VALIDATION_ERROR"

    # Deterministic request generation
    r_gen = client.post(
        "/api/generate-requests",
        json={
            "config": _ariel_dict(),
            "generator_options": {"num_requests": 15, "duration_s": 30.0},
        },
    )
    assert r_gen.status_code == 200
    gen_data = r_gen.json()
    assert gen_data["count"] == 15
    assert gen_data["requests_csv"].startswith("request_id,time_s,src,dst\n")


def test_simulate_local_and_remote_side_by_side_and_error_cases() -> None:
    """/api/simulate defaults to smart_dd, matches 004-allocator, and supports remote URLs."""
    remote_app = create_app()
    remote_test_client = TestClient(remote_app)

    def _remote_factory(base_url: str, *, algorithm: str = "smart_dd", timeout_s: float = 10.0):
        return RemoteAllocatorClient(
            base_url,
            algorithm=algorithm,
            timeout_s=timeout_s,
            http_client=remote_test_client,
        )

    app = create_app(remote_client_factory=_remote_factory)
    client = TestClient(app)
    cfg_dict = _ariel_dict()
    cfg = parse_simulation_config(cfg_dict)
    gen_opts = {"num_requests": 20, "duration_s": 30.0}

    # Default run -> [smart_dd]
    r_def = client.post(
        "/api/simulate",
        json={"config": cfg_dict, "generator_options": gen_opts},
    )
    assert r_def.status_code == 200
    def_data = r_def.json()
    assert [res["key"] for res in def_data["results"]] == ["smart_dd"]
    assert def_data["request_count"] == 20
    assert def_data["requests_csv"].startswith("request_id,time_s,src,dst\n")
    assert def_data["results"][0]["output_csv"].startswith(
        "request_id,time_s,src,dst,elevator_id,event,floor\n"
    )

    # Local + remote side-by-side comparison matching headless benchmark
    r_cmp = client.post(
        "/api/simulate",
        json={
            "config": cfg_dict,
            "algorithms": ["fcfs", "scan", "smart_dd"],
            "remote_allocators": [
                {
                    "name": "Friend Smart DD",
                    "base_url": "http://testserver",
                    "algorithm": "smart_dd",
                }
            ],
            "generator_options": gen_opts,
        },
    )
    assert r_cmp.status_code == 200
    cmp_data = r_cmp.json()
    assert [res["key"] for res in cmp_data["results"]] == [
        "fcfs",
        "scan",
        "smart_dd",
        "remote:Friend Smart DD",
    ]
    headless = run_benchmark(
        cfg,
        generate_requests(cfg, GeneratorOptions(num_requests=20, duration_s=30.0)),
        algorithms=["fcfs", "scan", "smart_dd"],
    )
    for idx, entry in enumerate(headless):
        assert (
            cmp_data["results"][idx]["metrics"]["total_time_s"]["avg"]
            == entry.metrics.total_time_s.avg
        )
    # Remote result matches local smart_dd
    assert cmp_data["results"][3]["source"] == "remote"
    assert cmp_data["results"][3]["metrics"] == cmp_data["results"][2]["metrics"]

    # Explicit empty algorithms + empty remote_allocators -> 422
    r_empty = client.post(
        "/api/simulate",
        json={"config": cfg_dict, "algorithms": []},
    )
    assert r_empty.status_code == 422
    assert r_empty.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"

    # Mutually exclusive requests and requests_csv -> 422
    r_both = client.post(
        "/api/simulate",
        json={
            "config": cfg_dict,
            "requests": [{"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 5}],
            "requests_csv": "request_id,time_s,src,dst\nR1,0.0,0,5\n",
        },
    )
    assert r_both.status_code == 422
    assert r_both.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"


def test_replay_validation_and_metrics() -> None:
    """/api/replay validates output.csv (including ASSIGN-only rows) and rejects mismatches."""
    client = TestClient(create_app())
    cfg_dict = _ariel_dict()

    valid_output_csv = (
        "request_id,time_s,src,dst,elevator_id,event,floor\n"
        "R1,1.0,0,5,E1,ASSIGN,0\n"
        "R1,3.0,0,5,E1,PICKUP,0\n"
        "R1,10.0,0,5,E1,DROPOFF,5\n"
        "R2,2.0,0,12,E2,ASSIGN,0\n"
    )
    r_ok = client.post(
        "/api/replay",
        json={"config": cfg_dict, "output_csv": valid_output_csv},
    )
    assert r_ok.status_code == 200
    data = r_ok.json()
    assert data["event_count"] == 4
    assert data["metrics"]["completed_count"] == 1
    assert data["metrics"]["unboarded_count"] == 1
    assert data["metrics"]["total_time_s"]["avg"] == 9.0

    # Unknown elevator_id -> 422 CONTRACT_VALIDATION_ERROR
    bad_elev_csv = (
        "request_id,time_s,src,dst,elevator_id,event,floor\n"
        "R1,1.0,0,5,E99,ASSIGN,0\n"
    )
    r_bad_elev = client.post(
        "/api/replay",
        json={"config": cfg_dict, "output_csv": bad_elev_csv},
    )
    assert r_bad_elev.status_code == 422
    assert r_bad_elev.json()["error"]["code"] == "CONTRACT_VALIDATION_ERROR"

    # Floor not served by E2 -> 422 CONTRACT_VALIDATION_ERROR
    bad_floor_csv = (
        "request_id,time_s,src,dst,elevator_id,event,floor\n"
        "R1,1.0,2,5,E2,ASSIGN,2\n"
    )
    r_bad_floor = client.post(
        "/api/replay",
        json={"config": cfg_dict, "output_csv": bad_floor_csv},
    )
    assert r_bad_floor.status_code == 422
    assert r_bad_floor.json()["error"]["code"] == "CONTRACT_VALIDATION_ERROR"


def test_openapi_cors_and_core_packages_have_zero_web_dependencies() -> None:
    """OpenAPI /docs and CORS headers work; core domain packages import zero web libraries."""
    client = TestClient(create_app())
    r_docs = client.get("/docs")
    assert r_docs.status_code == 200

    r_cors = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:8001",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r_cors.status_code == 200
    assert r_cors.headers.get("access-control-allow-origin") == "*"

    forbidden_prefixes = (
        "fastapi",
        "starlette",
        "uvicorn",
        "httpx",
        "http.server",
        "smart_elevator.api",
        "smart_elevator.gui",
    )
    for pkg in ("contract", "generator", "simulator", "allocator"):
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
                    assert not name.startswith(forbidden_prefixes), (
                        f"{py_file} must not import {name}"
                    )

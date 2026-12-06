"""Tests for headless run_benchmark, format_benchmark_table, and allocator CLI."""

from __future__ import annotations

import json
from pathlib import Path

from smart_elevator.allocator import (
    format_benchmark_table,
    run_benchmark,
)
from smart_elevator.allocator.__main__ import main
from smart_elevator.contract import parse_simulation_config
from smart_elevator.generator import (
    GeneratorOptions,
    generate_requests,
    generate_requests_to_csv,
)

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def test_run_benchmark_default_and_table_formatting() -> None:
    """run_benchmark defaults to smart_dd and formats clean comparison tables."""
    cfg = parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))
    reqs = generate_requests(cfg, GeneratorOptions(num_requests=25, duration_s=30.0))

    default_res = run_benchmark(cfg, reqs)
    assert len(default_res) == 1
    assert default_res[0].algorithm == "smart_dd"

    multi_1 = run_benchmark(cfg, reqs, algorithms=["fcfs", "scan", "smart_dd"])
    multi_2 = run_benchmark(cfg, reqs, algorithms=["fcfs", "scan", "smart_dd"])
    assert multi_1 == multi_2
    assert [e.algorithm for e in multi_1] == ["fcfs", "scan", "smart_dd"]

    table = format_benchmark_table(multi_1)
    assert "FCFS (Shortest Queue)" in table
    assert "SCAN (Directional Nearest-Car)" in table
    assert "Smart DD (Trajectory Cost)" in table
    assert "Avg Total (s)" in table


def test_cli_default_all_requests_and_error(tmp_path: Path, capsys) -> None:
    """CLI defaults to smart_dd, supports --all and --requests, and exits non-zero on error."""
    # Default run -> smart_dd only
    code_default = main(
        [
            "--config",
            str(EXAMPLE_CONFIG_PATH),
            "--num-requests",
            "15",
            "--duration-s",
            "20",
        ]
    )
    assert code_default == 0
    out_default = capsys.readouterr().out
    assert "Smart DD (Trajectory Cost)" in out_default
    assert "FCFS (Shortest Queue)" not in out_default

    # --all with explicit requests.csv
    cfg = parse_simulation_config(json.loads(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8")))
    req_csv = tmp_path / "requests.csv"
    generate_requests_to_csv(cfg, req_csv, GeneratorOptions(num_requests=20, duration_s=30.0))

    code_all = main(
        [
            "--config",
            str(EXAMPLE_CONFIG_PATH),
            "--requests",
            str(req_csv),
            "--all",
        ]
    )
    assert code_all == 0
    out_all = capsys.readouterr().out
    assert "FCFS (Shortest Queue)" in out_all
    assert "SCAN (Directional Nearest-Car)" in out_all
    assert "Smart DD (Trajectory Cost)" in out_all

    # Unknown algorithm -> exit 1
    code_err = main(
        [
            "--config",
            str(EXAMPLE_CONFIG_PATH),
            "--algorithms",
            "missing_algo",
        ]
    )
    assert code_err == 1
    assert "Error:" in capsys.readouterr().err

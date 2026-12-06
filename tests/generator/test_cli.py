"""CLI tests for python -m smart_elevator.generator."""

from __future__ import annotations

from pathlib import Path

from smart_elevator.contract import parse_simulation_config, read_requests_csv
from smart_elevator.generator.__main__ import main

EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "example.config.json"


def test_cli_generates_valid_requests_csv(tmp_path: Path, capsys) -> None:
    """CLI writes valid CONTRACT.md requests.csv and exits 0."""
    out_csv = tmp_path / "out" / "requests.csv"
    exit_code = main(
        [
            "--config",
            str(EXAMPLE_CONFIG_PATH),
            "--out",
            str(out_csv),
            "--num-requests",
            "15",
            "--duration-s",
            "45",
            "--arrival-mode",
            "poisson",
        ]
    )
    assert exit_code == 0
    assert out_csv.is_file()

    cfg = parse_simulation_config(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"))
    loaded = read_requests_csv(out_csv, building=cfg.building)
    assert len(loaded) == 15
    assert all(0.5 <= r.time_s <= 45.0 for r in loaded)

    captured = capsys.readouterr()
    assert "Generated 15 requests" in captured.out


def test_cli_returns_nonzero_on_invalid_inputs(tmp_path: Path, capsys) -> None:
    """CLI exits non-zero and prints an error on missing config or invalid options."""
    out_csv = tmp_path / "requests.csv"

    assert main(["--config", str(tmp_path / "missing.json"), "--out", str(out_csv)]) == 1
    assert "Error:" in capsys.readouterr().err

    assert (
        main(
            [
                "--config",
                str(EXAMPLE_CONFIG_PATH),
                "--out",
                str(out_csv),
                "--duration-s",
                "-1",
            ]
        )
        == 1
    )
    assert "Error:" in capsys.readouterr().err

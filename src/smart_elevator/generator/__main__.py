"""CLI entry point for generating requests.csv from a CONTRACT.md config.json."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from smart_elevator.contract import ContractValidationError, parse_simulation_config
from smart_elevator.generator.engine import generate_requests_to_csv
from smart_elevator.generator.options import GeneratorOptions


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m smart_elevator.generator",
        description="Generate deterministic CONTRACT.md requests.csv from config.json.",
    )
    parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Path to input config.json conforming to CONTRACT.md.",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Path to output requests.csv.",
    )
    parser.add_argument(
        "--num-requests",
        type=int,
        default=None,
        help="Exact request count (default: min(100, occupants) or 50).",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=20.0,
        help="Simulation arrival window in seconds (default: 20.0).",
    )
    parser.add_argument(
        "--arrival-mode",
        choices=("uniform", "poisson"),
        default="uniform",
        help="Arrival timing distribution (default: uniform).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the request generator CLI and return exit code."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        raw_config = args.config.read_text(encoding="utf-8")
        config = parse_simulation_config(raw_config)
        options = GeneratorOptions(
            num_requests=args.num_requests,
            duration_s=args.duration_s,
            arrival_mode=args.arrival_mode,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        requests = generate_requests_to_csv(config, args.out, options)
    except (OSError, ContractValidationError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Generated {len(requests)} requests (seed={config.seed}, "
        f"mode={options.arrival_mode}, duration_s={options.duration_s}) -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

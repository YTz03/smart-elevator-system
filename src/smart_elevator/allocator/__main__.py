"""CLI entry point for running and benchmarking elevator allocation algorithms."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from smart_elevator.allocator.base import DEFAULT_ALGORITHM
from smart_elevator.allocator.benchmark import format_benchmark_table, run_benchmark
from smart_elevator.allocator.registry import list_algorithms
from smart_elevator.contract import (
    SmartElevatorError,
    parse_simulation_config,
    read_requests_csv,
)
from smart_elevator.generator import GeneratorOptions, generate_requests


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m smart_elevator.allocator",
        description="Run or benchmark smart elevator allocation algorithms.",
    )
    parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Path to CONTRACT.md config.json.",
    )
    parser.add_argument(
        "--requests",
        type=Path,
        default=None,
        help="Optional requests.csv (if omitted, generates requests from config).",
    )
    parser.add_argument(
        "--algorithms",
        type=str,
        default=None,
        help=f"Comma-separated algorithm keys (default: {DEFAULT_ALGORITHM}).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all registered and discovered algorithms side-by-side.",
    )
    parser.add_argument(
        "--plugins-dir",
        type=Path,
        default=None,
        help="Optional directory of drop-in *.py allocator plugins.",
    )
    parser.add_argument(
        "--num-requests",
        type=int,
        default=None,
        help="Override generated request count when --requests is omitted.",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=60.0,
        help="Generated workload duration in seconds (default: 60.0).",
    )
    parser.add_argument(
        "--arrival-mode",
        choices=("uniform", "poisson"),
        default="uniform",
        help="Generated arrival timing distribution (default: uniform).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the allocator benchmark CLI and return exit code."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        config = parse_simulation_config(args.config.read_text(encoding="utf-8"))
        if args.requests is not None:
            requests = read_requests_csv(args.requests, building=config.building)
        else:
            gen_opts = GeneratorOptions(
                num_requests=args.num_requests,
                duration_s=args.duration_s,
                arrival_mode=args.arrival_mode,
            )
            requests = generate_requests(config, gen_opts)

        if args.all:
            algo_keys = [e.key for e in list_algorithms(plugins_dir=args.plugins_dir)]
        elif args.algorithms is not None:
            algo_keys = [k.strip() for k in args.algorithms.split(",") if k.strip()]
        else:
            algo_keys = [DEFAULT_ALGORITHM]

        entries = run_benchmark(
            config,
            requests,
            algorithms=algo_keys,
            plugins_dir=args.plugins_dir,
        )
    except (OSError, SmartElevatorError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Building: {config.building.name} | Seed: {config.seed} | Requests: {len(requests)}"
    )
    print(format_benchmark_table(entries))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

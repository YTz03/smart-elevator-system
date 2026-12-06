"""Headless side-by-side benchmark runner for elevator allocation algorithms."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from smart_elevator.allocator.base import DEFAULT_ALGORITHM
from smart_elevator.allocator.registry import _build_registry
from smart_elevator.contract import Request, SimulationConfig, SimulationMetrics
from smart_elevator.simulator import BuildingSimulator, SimulatorOptions


@dataclass(frozen=True)
class BenchmarkEntry:
    """Benchmark metrics for a single algorithm on a shared workload."""

    algorithm: str
    display_name: str
    metrics: SimulationMetrics
    re_request_count: int


def run_benchmark(
    config: SimulationConfig,
    requests: Sequence[Request],
    *,
    algorithms: Sequence[str] | None = None,
    plugins_dir: Path | None = None,
    simulator_options: SimulatorOptions | None = None,
) -> list[BenchmarkEntry]:
    """Run selected algorithms (defaults to `[smart_dd]`) on identical inputs."""
    reg = _build_registry(plugins_dir)
    selected = list(algorithms) if algorithms is not None else [DEFAULT_ALGORITHM]

    results: list[BenchmarkEntry] = []
    for key in selected:
        entry = reg.get(key)
        sim = BuildingSimulator(
            config=config,
            allocator=entry.factory(),
            options=simulator_options,
        )
        sim_res = sim.run(requests)
        results.append(
            BenchmarkEntry(
                algorithm=entry.key,
                display_name=entry.display_name,
                metrics=sim_res.metrics,
                re_request_count=sim_res.re_request_count,
            )
        )
    return results


def format_benchmark_table(entries: Sequence[BenchmarkEntry]) -> str:
    """Format side-by-side benchmark results as a readable fixed-width table."""
    headers = (
        "Algorithm",
        "Completed",
        "Retries",
        "Avg Wait (s)",
        "Avg Ride (s)",
        "Avg Total (s)",
        "Max Total (s)",
    )
    rows = [
        (
            e.display_name,
            str(e.metrics.completed_count),
            str(e.re_request_count),
            f"{e.metrics.wait_time_s.avg:.2f}",
            f"{e.metrics.ride_time_s.avg:.2f}",
            f"{e.metrics.total_time_s.avg:.2f}",
            f"{e.metrics.total_time_s.max:.2f}",
        )
        for e in entries
    ]
    widths = [
        max(len(headers[i]), *(len(r[i]) for r in rows)) if rows else len(headers[i])
        for i in range(len(headers))
    ]

    def _fmt(cols: tuple[str, ...]) -> str:
        return " | ".join(
            col.ljust(widths[i]) if i == 0 else col.rjust(widths[i])
            for i, col in enumerate(cols)
        )

    sep = "-+-".join("-" * w for w in widths)
    lines = [_fmt(headers), sep, *(_fmt(r) for r in rows)]
    return "\n".join(lines)

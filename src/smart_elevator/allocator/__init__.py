"""Pure elevator allocation algorithms, registry, and benchmark runner."""

from smart_elevator.allocator.algorithms import (
    FCFSAllocator,
    SCANAllocator,
    SmartDestinationDispatchAllocator,
)
from smart_elevator.allocator.base import DEFAULT_ALGORITHM, BaseAllocator
from smart_elevator.allocator.benchmark import (
    BenchmarkEntry,
    format_benchmark_table,
    run_benchmark,
)
from smart_elevator.allocator.registry import (
    ALGORITHMS_DIR,
    AlgorithmEntry,
    AlgorithmRegistry,
    create_allocator,
    discover_plugin_algorithms,
    list_algorithms,
    register_algorithm,
)

__all__ = [
    "ALGORITHMS_DIR",
    "DEFAULT_ALGORITHM",
    "AlgorithmEntry",
    "AlgorithmRegistry",
    "BaseAllocator",
    "BenchmarkEntry",
    "FCFSAllocator",
    "SCANAllocator",
    "SmartDestinationDispatchAllocator",
    "create_allocator",
    "discover_plugin_algorithms",
    "format_benchmark_table",
    "list_algorithms",
    "register_algorithm",
    "run_benchmark",
]

# Public API Contract: `smart_elevator.allocator` (`004-allocator`)

**Date**: 2026-12-06  
**Feature**: `004-allocator`

All public symbols are re-exported from `smart_elevator.allocator.__init__`.

---

## 1. Allocator Classes (`base.py`, `fcfs.py`, `scan.py`, `smart_dd.py`)

| Symbol | Interface / Defaults | Behavior |
| :--- | :--- | :--- |
| `DEFAULT_ALGORITHM` | `"smart_dd"` | Default algorithm key across registry and CLI. |
| `BaseAllocator` | `init(SimulationConfig)`, `update_state(ElevatorState)`, `allocate(Request) -> Response` | Shared base enforcing Rule 8 eligibility, `None`-safe sensor access, and `AllocationError` on uninitialized/unservable calls. |
| `FCFSAllocator` | `ALGORITHM_KEY = "fcfs"` | Shortest-queue baseline. |
| `SCANAllocator` | `ALGORITHM_KEY = "scan"` | Directional nearest-car sweep baseline. |
| `SmartDestinationDispatchAllocator` | `ALGORITHM_KEY = "smart_dd"` | Trajectory Insertion Cost Destination-Dispatch optimizer. |

---

## 2. Registry & Discovery (`registry.py`)

| Function / Class | Signature | Behavior |
| :--- | :--- | :--- |
| `AlgorithmEntry` | `(key, display_name, factory)` | Registered algorithm metadata + constructor. |
| `AlgorithmRegistry` | `.register(key, factory, display_name=None)`, `.get(key=DEFAULT_ALGORITHM)`, `.create(key=DEFAULT_ALGORITHM)`, `.list_entries()` | Isolated or default registry instance. |
| `discover_plugin_algorithms` | `(plugins_dir: Path, registry: AlgorithmRegistry \| None = None) -> list[AlgorithmEntry]` | Safely scans `*.py` files in `plugins_dir` for allocator classes (supporting both `init` and `configure` methods); skips missing dirs or non-plugin files gracefully. |
| `register_algorithm` | `(key: str, factory: Callable, display_name: str \| None = None) -> None` | Registers an algorithm into the default registry. |
| `list_algorithms` | `(plugins_dir: Path \| None = None) -> list[AlgorithmEntry]` | Lists all registered (and optionally discovered plugin) algorithms. |
| `create_allocator` | `(name: str = DEFAULT_ALGORITHM, plugins_dir: Path \| None = None) -> AllocatorProtocol` | Instantiates the named algorithm (defaults to `"smart_dd"`). Raises `AllocationError` if unknown. |

---

## 3. Benchmark & CLI (`benchmark.py`, `__main__.py`)

| Symbol | Signature | Behavior |
| :--- | :--- | :--- |
| `BenchmarkEntry` | `(algorithm, display_name, metrics, re_request_count)` | Per-algorithm benchmark result. |
| `run_benchmark` | `(config: SimulationConfig, requests: Sequence[Request], algorithms: Sequence[str] \| None = None, plugins_dir: Path \| None = None, simulator_options: SimulatorOptions \| None = None) -> list[BenchmarkEntry]` | Runs each algorithm (defaults to `[DEFAULT_ALGORITHM]` when `algorithms is None`) on identical inputs via `BuildingSimulator`. |
| `format_benchmark_table` | `(entries: Sequence[BenchmarkEntry]) -> str` | Formats side-by-side ASCII table (`Algorithm`, `Completed`, `Retries`, `Avg Wait`, `Avg Ride`, `Avg Total`, `Max Total`). |

### CLI (`python -m smart_elevator.allocator`)
```bash
python -m smart_elevator.allocator \
  --config <path/to/config.json> \
  [--requests <path/to/requests.csv>] \
  [--algorithms smart_dd | fcfs,scan,smart_dd | --all] \
  [--plugins-dir <path/to/algorithms>] \
  [--num-requests N] [--duration-s D] [--arrival-mode uniform|poisson]
```
Defaults to `--algorithms smart_dd` when neither `--algorithms` nor `--all` is passed.

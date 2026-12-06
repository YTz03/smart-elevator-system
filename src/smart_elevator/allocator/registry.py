"""Pluggable allocator registry and optional drop-in plugin discovery."""

from __future__ import annotations

import importlib.util
import inspect
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from smart_elevator.allocator.algorithms import (
    FCFSAllocator,
    SCANAllocator,
    SmartDestinationDispatchAllocator,
)
from smart_elevator.allocator.base import DEFAULT_ALGORITHM
from smart_elevator.contract import (
    AllocationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
)

ALGORITHMS_DIR: Path = Path(__file__).resolve().parent / "algorithms"
_BUILTIN_ALGORITHM_FILES: frozenset[str] = frozenset({"fcfs.py", "scan.py", "smart_dd.py"})


@dataclass(frozen=True)
class AlgorithmEntry:
    """Catalog entry for a registered or discovered allocator."""

    key: str
    display_name: str
    factory: Callable[[], Any]


class _ConfigureToInitAdapter:
    """Adapts external plugins that implement `configure(config)` instead of `init(config)`."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def init(self, config: SimulationConfig) -> None:
        self._inner.configure(config)

    def update_state(self, state: ElevatorState) -> None:
        self._inner.update_state(state)

    def allocate(self, request: Request) -> Response:
        return self._inner.allocate(request)


def _wrap_plugin_factory(cls: type[Any], uses_init: bool) -> Callable[[], Any]:
    if uses_init:
        return cls
    return lambda: _ConfigureToInitAdapter(cls())


def _detect_plugin_class(obj: Any, module_name: str) -> tuple[bool, bool]:
    """Return `(is_plugin, uses_init)` for a candidate class in `module_name`."""
    if not inspect.isclass(obj) or obj.__module__ != module_name:
        return (False, False)
    has_common = callable(getattr(obj, "update_state", None)) and callable(
        getattr(obj, "allocate", None)
    )
    if not has_common:
        return (False, False)
    if callable(getattr(obj, "init", None)):
        return (True, True)
    if callable(getattr(obj, "configure", None)):
        return (True, False)
    return (False, False)


class AlgorithmRegistry:
    """Registry mapping normalized algorithm keys to allocator factories."""

    def __init__(
        self,
        *,
        include_builtins: bool = True,
        auto_discover: bool = True,
        algorithms_dir: Path | None = None,
    ) -> None:
        self._entries: dict[str, AlgorithmEntry] = {}
        self.default_key: str = DEFAULT_ALGORITHM
        if include_builtins:
            self.register(
                FCFSAllocator.ALGORITHM_KEY,
                FCFSAllocator,
                display_name=FCFSAllocator.ALGORITHM_NAME,
            )
            self.register(
                SCANAllocator.ALGORITHM_KEY,
                SCANAllocator,
                display_name=SCANAllocator.ALGORITHM_NAME,
            )
            self.register(
                SmartDestinationDispatchAllocator.ALGORITHM_KEY,
                SmartDestinationDispatchAllocator,
                display_name=SmartDestinationDispatchAllocator.ALGORITHM_NAME,
            )
        if auto_discover:
            target_dir = algorithms_dir if algorithms_dir is not None else ALGORITHMS_DIR
            skip = _BUILTIN_ALGORITHM_FILES if algorithms_dir is None else None
            discover_plugin_algorithms(target_dir, registry=self, skip_files=skip)

    def register(
        self,
        key: str,
        factory: Callable[[], Any],
        display_name: str | None = None,
    ) -> None:
        """Register an allocator factory under normalized `key`."""
        norm = key.strip().lower()
        if not norm:
            raise AllocationError("Algorithm key cannot be empty")
        self._entries[norm] = AlgorithmEntry(
            key=norm,
            display_name=display_name or key,
            factory=factory,
        )

    def get(self, key: str = DEFAULT_ALGORITHM) -> AlgorithmEntry:
        """Retrieve `AlgorithmEntry` for `key` (defaults to `smart_dd`)."""
        norm = key.strip().lower()
        if norm not in self._entries:
            available = ", ".join(self._entries.keys())
            raise AllocationError(
                f"Unknown algorithm '{key}'. Available algorithms: {available}"
            )
        return self._entries[norm]

    def create(self, key: str = DEFAULT_ALGORITHM) -> Any:
        """Instantiate an allocator for `key` (defaults to `smart_dd`)."""
        return self.get(key).factory()

    def list_entries(self) -> list[AlgorithmEntry]:
        """Return all registered algorithm entries in insertion order."""
        return list(self._entries.values())


def discover_plugin_algorithms(
    plugins_dir: Path,
    registry: AlgorithmRegistry | None = None,
    *,
    skip_files: frozenset[str] | None = None,
) -> list[AlgorithmEntry]:
    """Safely scan `plugins_dir/*.py` for drop-in allocator classes.

    Supports classes implementing `init`/`update_state`/`allocate` as well as
    external plugins using `configure`/`update_state`/`allocate`.
    Missing directories and non-plugin files are skipped gracefully.
    """
    if not plugins_dir.is_dir():
        return []

    discovered: list[AlgorithmEntry] = []
    for py_file in sorted(plugins_dir.glob("*.py")):
        if py_file.name.startswith("_") or (
            skip_files is not None and py_file.name in skip_files
        ):
            continue
        mod_name = f"smart_elevator_plugin_{py_file.stem}"
        try:
            spec = importlib.util.spec_from_file_location(mod_name, py_file)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except (ImportError, SyntaxError, OSError, RuntimeError) as exc:
            logging.getLogger(__name__).warning(
                "Skipping invalid allocator plugin %s: %s", py_file.name, exc
            )
            continue

        for _name, obj in inspect.getmembers(module):
            is_plugin, uses_init = _detect_plugin_class(obj, mod_name)
            if not is_plugin:
                continue
            key = str(getattr(obj, "ALGORITHM_KEY", py_file.stem)).strip().lower()
            display_name = str(getattr(obj, "ALGORITHM_NAME", obj.__name__))
            entry = AlgorithmEntry(
                key=key,
                display_name=display_name,
                factory=_wrap_plugin_factory(obj, uses_init),
            )
            discovered.append(entry)
            if registry is not None:
                registry.register(entry.key, entry.factory, display_name=entry.display_name)
            break

    return discovered


_DEFAULT_REGISTRY = AlgorithmRegistry()


def _build_registry(plugins_dir: Path | None = None) -> AlgorithmRegistry:
    if plugins_dir is None:
        return _DEFAULT_REGISTRY
    reg = AlgorithmRegistry(include_builtins=False, auto_discover=False)
    for entry in _DEFAULT_REGISTRY.list_entries():
        reg.register(entry.key, entry.factory, display_name=entry.display_name)
    discover_plugin_algorithms(plugins_dir, registry=reg)
    return reg


def register_algorithm(
    key: str,
    factory: Callable[[], Any],
    display_name: str | None = None,
) -> None:
    """Register an allocator factory in the default global registry."""
    _DEFAULT_REGISTRY.register(key, factory, display_name=display_name)


def list_algorithms(plugins_dir: Path | None = None) -> list[AlgorithmEntry]:
    """List built-in (and optionally discovered plugin) algorithms."""
    return _build_registry(plugins_dir).list_entries()


def create_allocator(
    name: str = DEFAULT_ALGORITHM,
    plugins_dir: Path | None = None,
) -> Any:
    """Instantiate an allocator by name (defaults to `smart_dd`)."""
    return _build_registry(plugins_dir).create(name)

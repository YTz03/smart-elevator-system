"""Tests for AlgorithmRegistry, default smart_dd, and drop-in plugin discovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from smart_elevator.allocator import (
    ALGORITHMS_DIR,
    DEFAULT_ALGORITHM,
    AlgorithmRegistry,
    FCFSAllocator,
    SCANAllocator,
    SmartDestinationDispatchAllocator,
    create_allocator,
    discover_plugin_algorithms,
    list_algorithms,
)
from smart_elevator.contract import AllocationError, Request, Response, SimulationConfig


def test_default_algorithm_and_builtins() -> None:
    """Default allocator is smart_dd and built-ins fcfs, scan, smart_dd are registered."""
    assert ALGORITHMS_DIR.is_dir()
    assert DEFAULT_ALGORITHM == "smart_dd"
    assert isinstance(create_allocator(), SmartDestinationDispatchAllocator)
    assert isinstance(create_allocator("fcfs"), FCFSAllocator)
    assert isinstance(create_allocator("scan"), SCANAllocator)

    keys = [e.key for e in list_algorithms()]
    assert keys[:3] == ["fcfs", "scan", "smart_dd"]

    with pytest.raises(AllocationError, match="Unknown algorithm"):
        create_allocator("nonexistent_algo")


def test_algorithms_dir_auto_discovers_drop_in_files(tmp_path: Path) -> None:
    """Dropping a *.py file into algorithms_dir auto-registers it alongside built-ins."""
    (tmp_path / "friend_algo.py").write_text(
        "from smart_elevator.contract import Response\n"
        "class FriendAlgo:\n"
        "    ALGORITHM_KEY = 'friend'\n"
        "    ALGORITHM_NAME = 'Friend Algo'\n"
        "    def init(self, config): self.cfg = config\n"
        "    def update_state(self, state): pass\n"
        "    def allocate(self, request):\n"
        "        return Response(request_id=request.request_id, elevator_id=self.cfg.building.elevators[0].id)\n",
        encoding="utf-8",
    )

    reg = AlgorithmRegistry(algorithms_dir=tmp_path)
    keys = [e.key for e in reg.list_entries()]
    assert keys == ["fcfs", "scan", "smart_dd", "friend"]
    assert isinstance(reg.create("fcfs"), FCFSAllocator)
    assert isinstance(reg.create(), SmartDestinationDispatchAllocator)
    assert reg.create("friend").__class__.__name__ == "FriendAlgo"


def test_custom_registration_and_plugin_discovery(tmp_path: Path) -> None:
    """Registry supports custom classes and drop-in plugins using either init() or configure()."""
    reg = AlgorithmRegistry()

    # Plugin 1: standard init() interface
    (tmp_path / "my_init_algo.py").write_text(
        "from smart_elevator.contract import Response\n"
        "class MyInitAlgo:\n"
        "    ALGORITHM_KEY = 'my_init'\n"
        "    ALGORITHM_NAME = 'My Init Algo'\n"
        "    def init(self, config): self.cfg = config\n"
        "    def update_state(self, state): pass\n"
        "    def allocate(self, request):\n"
        "        return Response(request_id=request.request_id, elevator_id=self.cfg.building.elevators[0].id)\n",
        encoding="utf-8",
    )

    # Plugin 2: legacy configure() interface (like Omer's algorithms/*.py)
    (tmp_path / "legacy_cfg_algo.py").write_text(
        "from smart_elevator.contract import Response\n"
        "class LegacyAlgo:\n"
        "    ALGORITHM_NAME = 'Legacy Configure Algo'\n"
        "    def configure(self, config): self.cfg = config\n"
        "    def update_state(self, state): pass\n"
        "    def allocate(self, request):\n"
        "        return Response(request_id=request.request_id, elevator_id=self.cfg.building.elevators[0].id)\n",
        encoding="utf-8",
    )

    # Non-plugin / broken file should be skipped gracefully
    (tmp_path / "notes_not_algo.py").write_text("X = 123\n", encoding="utf-8")
    (tmp_path / "broken_syntax.py").write_text("def oops(:\n", encoding="utf-8")

    discovered = discover_plugin_algorithms(tmp_path, registry=reg)
    assert [d.key for d in discovered] == ["legacy_cfg_algo", "my_init"]

    # Missing directory returns [] safely
    assert discover_plugin_algorithms(tmp_path / "does_not_exist") == []

    # Verify legacy configure() plugin works via init() adapter
    legacy_inst = reg.create("legacy_cfg_algo")
    cfg = SimulationConfig.model_validate(
        {
            "seed": 1,
            "building": {
                "name": "B",
                "floors": {"min": 0, "max": 2},
                "elevators": [
                    {
                        "id": "E1",
                        "floors": {"min": 0, "max": 2},
                        "initial_floor": 0,
                        "max_weight_kg": 800,
                        "max_persons": 10,
                        "door_open_s": 1.0,
                        "door_close_s": 1.0,
                        "max_speed_floors_per_s": 1.0,
                        "acceleration_floors_per_s2": 0.5,
                        "boarding_time_s": {"mean": 1.0, "std": 0.0, "min": 0.3},
                    }
                ],
            },
        }
    )
    legacy_inst.init(cfg)
    resp = legacy_inst.allocate(Request(request_id="R1", time_s=0.0, src=0, dst=2))
    assert resp == Response(request_id="R1", elevator_id="E1")

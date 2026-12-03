"""Smoke tests verifying the Dockerized package layout and core dependencies."""

import importlib

import jsonschema
import pydantic


def test_subpackages_importable() -> None:
    """Verify the root package and all 6 component subpackages import cleanly."""
    subpackages = [
        "smart_elevator",
        "smart_elevator.contract",
        "smart_elevator.generator",
        "smart_elevator.simulator",
        "smart_elevator.allocator",
        "smart_elevator.api",
        "smart_elevator.gui",
    ]
    for name in subpackages:
        module = importlib.import_module(name)
        assert module is not None


def test_core_dependencies_available() -> None:
    """Verify Pydantic v2 and jsonschema are installed inside the container."""
    assert pydantic.__version__.startswith("2.")
    assert hasattr(jsonschema, "Draft202012Validator")

"""Contract-enforcing Simulator <-> Allocator boundary protocol."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from smart_elevator.contract import (
    AllocationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    validate_elevator_state_for_building,
    validate_response_for_request,
)


@runtime_checkable
class AllocatorProtocol(Protocol):
    """Hardware- and transport-agnostic allocator interface (CONTRACT.md)."""

    def init(self, config: SimulationConfig) -> None:
        """Initialize the allocator once with the building & elevator configuration."""
        ...

    def update_state(self, state: ElevatorState) -> None:
        """Receive a live telemetry snapshot for an elevator."""
        ...

    def allocate(self, request: Request) -> Response:
        """Assign an eligible elevator to a destination-dispatch request."""
        ...


class ValidatingAllocatorAdapter:
    """Wraps an AllocatorProtocol to enforce contract rules on every call."""

    def __init__(self, allocator: AllocatorProtocol) -> None:
        self._allocator = allocator
        self._config: SimulationConfig | None = None

    def init(self, config: SimulationConfig) -> None:
        """Initialize the underlying allocator and store active building config."""
        self._config = config
        self._allocator.init(config)

    def update_state(self, state: ElevatorState) -> None:
        """Validate `state` against the building and forward to the allocator."""
        if self._config is None:
            raise AllocationError("Allocator must be initialized via init() before update_state()")
        validate_elevator_state_for_building(state, self._config.building)
        self._allocator.update_state(state)

    def allocate(self, request: Request) -> Response:
        """Forward `request` to the allocator and enforce Rule 8 on its Response."""
        if self._config is None:
            raise AllocationError("Allocator must be initialized via init() before allocate()")
        response = self._allocator.allocate(request)
        validate_response_for_request(response, request, self._config.building)
        return response

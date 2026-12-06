"""Minimal stub allocator for standalone simulator testing."""

from __future__ import annotations

from smart_elevator.contract import (
    AllocationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
)


class FirstEligibleStubAllocator:
    """Assigns each request to the first configured elevator serving (src, dst)."""

    def __init__(self) -> None:
        self._config: SimulationConfig | None = None
        self.states: dict[str, ElevatorState] = {}

    def init(self, config: SimulationConfig) -> None:
        """Store configuration and initialize known elevator states."""
        self._config = config
        self.states = {
            elev.id: ElevatorState(
                elevator_id=elev.id,
                time_s=0.0,
                floor=elev.initial_floor,
                queue=[],
                persons=0,
                load_kg=0.0,
            )
            for elev in config.building.elevators
        }

    def update_state(self, state: ElevatorState) -> None:
        """Record the latest telemetry snapshot for an elevator."""
        self.states[state.elevator_id] = state

    def allocate(self, request: Request) -> Response:
        """Select the first elevator serving both `src` and `dst`."""
        if self._config is None:
            raise AllocationError("FirstEligibleStubAllocator has not been initialized")
        eligible = self._config.building.eligible_elevators(request.src, request.dst)
        if not eligible:
            raise AllocationError(
                f"No elevator serves request '{request.request_id}' "
                f"({request.src} -> {request.dst})"
            )
        return Response(request_id=request.request_id, elevator_id=eligible[0].id)

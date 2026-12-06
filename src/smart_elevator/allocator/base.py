"""Shared contract-compliant base class for pure elevator allocation algorithms."""

from __future__ import annotations

from abc import ABC, abstractmethod

from smart_elevator.contract import (
    AllocationError,
    Elevator,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
)

DEFAULT_ALGORITHM: str = "smart_dd"


def _infer_direction(floor: int, queue: list[int]) -> int:
    if not queue:
        return 0
    if queue[0] > floor:
        return 1
    if queue[0] < floor:
        return -1
    return 0


def insert_look_stops(
    cur_floor: int,
    queue: list[int],
    src: int,
    dst: int,
) -> tuple[list[int], int, int]:
    """Insert (src, dst) into `queue` in directional LOOK order (src before dst).

    Preserves `queue[0]` when non-empty (locked committed leg) and returns
    `(new_queue, idx_src, idx_dst)`.
    """
    if not queue:
        return ([src, dst], 0, 1)

    locked = queue[0]
    remaining = list(queue[1:])
    direction = _infer_direction(cur_floor, queue)

    # Collect unique stops after locked leg, preserving direction via LOOK sweep
    stops: set[int] = set(remaining)
    stops.add(src)

    # Order stops starting from `locked` with direction `direction`
    ordered: list[int] = [locked]
    v_floor = locked
    v_dir = direction if direction != 0 else (1 if dst > src else -1)

    idx_src = 0 if locked == src else -1
    idx_dst = -1

    # Add dst once src has been reached (if locked == src, dst is already eligible)
    if locked == src:
        stops.add(dst)

    while stops:
        if v_dir >= 0:
            ahead = [f for f in stops if f >= v_floor]
            if ahead:
                nxt = min(ahead)
                v_dir = 1 if nxt > v_floor else v_dir
            else:
                nxt = max(stops)
                v_dir = -1
        else:
            ahead = [f for f in stops if f <= v_floor]
            if ahead:
                nxt = max(ahead)
                v_dir = -1 if nxt < v_floor else v_dir
            else:
                nxt = min(stops)
                v_dir = 1

        stops.remove(nxt)
        if not ordered or ordered[-1] != nxt:
            ordered.append(nxt)
        pos = len(ordered) - 1
        if nxt == src and idx_src == -1:
            idx_src = pos
            stops.add(dst)
        if nxt == dst and idx_src != -1 and idx_dst == -1 and pos >= idx_src:
            idx_dst = pos
        v_floor = nxt

    if idx_dst == -1:
        ordered.append(dst)
        idx_dst = len(ordered) - 1

    return ordered, idx_src, idx_dst


class BaseAllocator(ABC):
    """Base class handling contract lifecycle, Rule 8 filtering, and None-safe telemetry."""

    ALGORITHM_KEY: str = ""
    ALGORITHM_NAME: str = ""

    def __init__(self) -> None:
        self._config: SimulationConfig | None = None
        self._states: dict[str, ElevatorState] = {}
        self._pending_counts: dict[str, int] = {}

    def init(self, config: SimulationConfig) -> None:
        """Initialize the allocator once with building & elevator configuration."""
        self._config = config
        self._states = {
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
        self._pending_counts = {elev.id: 0 for elev in config.building.elevators}

    def update_state(self, state: ElevatorState) -> None:
        """Reconcile internal state with live telemetry from simulator or edge device."""
        config = self._require_initialized()
        if config.building.get_elevator(state.elevator_id) is None:
            raise AllocationError(
                f"ElevatorState references unknown elevator_id '{state.elevator_id}'"
            )
        self._states[state.elevator_id] = state.model_copy(
            update={"queue": list(state.queue)}
        )
        self._pending_counts[state.elevator_id] = 0

    def allocate(self, request: Request) -> Response:
        """Select an eligible elevator for `request` and update internal projection."""
        self._require_initialized()
        eligible = self._eligible_elevators(request)
        chosen = self._choose_elevator(request, eligible)
        self._record_assignment(chosen, request)
        return Response(request_id=request.request_id, elevator_id=chosen.id)

    def _require_initialized(self) -> SimulationConfig:
        if self._config is None:
            raise AllocationError(
                f"{type(self).__name__} must be initialized via init() before use"
            )
        return self._config

    def _eligible_elevators(self, request: Request) -> list[Elevator]:
        config = self._require_initialized()
        eligible = config.building.eligible_elevators(request.src, request.dst)
        if not eligible:
            raise AllocationError(
                f"No elevator serves request '{request.request_id}' "
                f"({request.src} -> {request.dst})"
            )
        return eligible

    @staticmethod
    def _safe_persons(state: ElevatorState) -> int:
        return int(state.persons) if state.persons is not None else 0

    @staticmethod
    def _safe_load_kg(state: ElevatorState) -> float:
        return float(state.load_kg) if state.load_kg is not None else 0.0

    @abstractmethod
    def _choose_elevator(self, request: Request, eligible: list[Elevator]) -> Elevator:
        """Select one elevator from `eligible` (guaranteed non-empty)."""

    def _record_assignment(self, elevator: Elevator, request: Request) -> None:
        """Update internal queue and pending count immediately after assignment."""
        st = self._states[elevator.id]
        new_queue, _idx_src, _idx_dst = insert_look_stops(
            st.floor, list(st.queue), request.src, request.dst
        )
        st.queue = new_queue
        self._pending_counts[elevator.id] = self._pending_counts.get(elevator.id, 0) + 1

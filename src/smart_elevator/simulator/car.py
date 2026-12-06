"""Per-elevator runtime state machine, capacity checks, and LOOK stop scheduler."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from smart_elevator.contract import Elevator, ElevatorState, Request
from smart_elevator.simulator.kinematics import position_at_time

CarStatus = Literal["IDLE", "MOVING", "DOORS_OPENING", "DOORS_CLOSING"]


@dataclass
class PassengerRecord:
    """Tracks an assigned or onboard passenger and their retry lineage."""

    base_request_id: str
    request: Request
    weight_kg: float
    retry_count: int = 0


def can_board(
    onboard: list[PassengerRecord],
    passenger: PassengerRecord,
    spec: Elevator,
) -> bool:
    """Return True if `passenger` fits within `max_persons` and `max_weight_kg`."""
    if len(onboard) + 1 > spec.max_persons:
        return False
    if len(onboard) == 0:
        return True
    current_load = sum(p.weight_kg for p in onboard)
    return current_load + passenger.weight_kg <= spec.max_weight_kg + 1e-9


def _pick_look_stop(
    stops: set[int],
    current_floor: int,
    direction: int,
) -> tuple[int, int] | None:
    """Select the next stop from `stops` using directional LOOK and return (stop, new_dir)."""
    if not stops:
        return None

    if direction > 0:
        ahead = [f for f in stops if f >= current_floor]
        if ahead:
            nxt = min(ahead)
            return nxt, (1 if nxt > current_floor else direction)
        nxt = max(stops)
        return nxt, -1

    if direction < 0:
        ahead = [f for f in stops if f <= current_floor]
        if ahead:
            nxt = max(ahead)
            return nxt, (-1 if nxt < current_floor else direction)
        nxt = min(stops)
        return nxt, 1

    # Idle (direction == 0): choose nearest stop, breaking ties toward lower floor
    nxt = min(stops, key=lambda f: (abs(f - current_floor), f))
    new_dir = 1 if nxt > current_floor else (-1 if nxt < current_floor else 0)
    return nxt, new_dir


@dataclass
class ElevatorCar:
    """Runtime physical state and LOOK schedule for a single elevator."""

    spec: Elevator
    status: CarStatus = "IDLE"
    current_floor: int = 0
    direction: int = 0
    leg_start_floor: int = 0
    leg_target_floor: int = 0
    leg_start_time: float = 0.0
    leg_arrive_time: float = 0.0
    waiting: list[PassengerRecord] = field(default_factory=list)
    onboard: list[PassengerRecord] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.current_floor = self.spec.initial_floor
        self.leg_start_floor = self.spec.initial_floor
        self.leg_target_floor = self.spec.initial_floor

    def next_target(self) -> int | None:
        """Select the next stop floor using capacity-aware directional LOOK."""
        stops: set[int] = {p.request.dst for p in self.onboard}
        # Only consider waiting pickups if the car is not already at person capacity
        if len(self.onboard) < self.spec.max_persons:
            for p in self.waiting:
                if p.request.src != self.current_floor or can_board(self.onboard, p, self.spec):
                    stops.add(p.request.src)

        picked = _pick_look_stop(stops, self.current_floor, self.direction)
        return picked[0] if picked is not None else None

    def floor_at(self, time_s: float, building_floors: frozenset[int]) -> int:
        """Return current floor, or last passed integer building floor if MOVING."""
        if self.status != "MOVING":
            return self.current_floor

        elapsed = max(0.0, time_s - self.leg_start_time)
        pos = position_at_time(
            self.leg_start_floor,
            self.leg_target_floor,
            elapsed,
            self.spec,
        )
        if self.leg_target_floor >= self.leg_start_floor:
            passed = [
                f for f in building_floors if self.leg_start_floor <= f <= pos + 1e-9
            ]
            return max(passed) if passed else self.leg_start_floor

        passed = [
            f for f in building_floors if pos - 1e-9 <= f <= self.leg_start_floor
        ]
        return min(passed) if passed else self.leg_start_floor

    def projected_queue(self) -> list[int]:
        """Return LOOK-ordered upcoming served stops, locking committed leg[0] if MOVING."""
        v_waiting = list(self.waiting)
        v_onboard = list(self.onboard)
        if not v_waiting and not v_onboard:
            return []

        queue: list[int] = []
        v_floor = self.current_floor
        v_dir = self.direction

        if self.status == "MOVING":
            locked = self.leg_target_floor
            queue.append(locked)
            v_floor = locked
            v_dir = 1 if locked > self.leg_start_floor else -1
            v_onboard = [p for p in v_onboard if p.request.dst != locked]
            still_waiting: list[PassengerRecord] = []
            for p in v_waiting:
                if p.request.src == locked and can_board(v_onboard, p, self.spec):
                    v_onboard.append(p)
                else:
                    still_waiting.append(p)
            v_waiting = still_waiting

        # Virtual LOOK sweep over remaining waiting + onboard passengers
        max_steps = (len(v_waiting) + len(v_onboard)) * 2 + 4
        for _ in range(max_steps):
            if not v_waiting and not v_onboard:
                break
            stops: set[int] = {p.request.dst for p in v_onboard}
            if len(v_onboard) < self.spec.max_persons:
                for p in v_waiting:
                    if p.request.src != v_floor or can_board(v_onboard, p, self.spec):
                        stops.add(p.request.src)
            if not stops:
                # Car full with waiting passengers elsewhere; must drop off onboard first
                stops = {p.request.dst for p in v_onboard}
            picked = _pick_look_stop(stops, v_floor, v_dir)
            if picked is None:
                break
            nxt, v_dir = picked
            if not queue or queue[-1] != nxt:
                queue.append(nxt)
            v_floor = nxt
            v_onboard = [p for p in v_onboard if p.request.dst != nxt]
            still_waiting = []
            for p in v_waiting:
                if p.request.src == nxt and can_board(v_onboard, p, self.spec):
                    v_onboard.append(p)
                else:
                    still_waiting.append(p)
            v_waiting = still_waiting

        return queue

    def to_elevator_state(
        self, time_s: float, building_floors: frozenset[int]
    ) -> ElevatorState:
        """Build a live CONTRACT.md ElevatorState snapshot at `time_s`."""
        return ElevatorState(
            elevator_id=self.spec.id,
            time_s=round(time_s, 6),
            floor=self.floor_at(time_s, building_floors),
            queue=self.projected_queue(),
            persons=len(self.onboard),
            load_kg=round(sum(p.weight_kg for p in self.onboard), 1),
        )

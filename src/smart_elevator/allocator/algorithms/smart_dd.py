"""Smart Destination-Dispatch (Trajectory Insertion Cost) allocator."""

from __future__ import annotations

import math

from smart_elevator.allocator.base import BaseAllocator, insert_look_stops
from smart_elevator.contract import ContractValidationError, Elevator, Request


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _estimate_travel_s(distance_floors: int, elevator: Elevator) -> float:
    """Self-contained CONTRACT.md Section 7 symmetric kinematics estimate."""
    d = abs(distance_floors)
    if d == 0:
        return 0.0
    v_max = float(elevator.max_speed_floors_per_s)
    a = float(elevator.acceleration_floors_per_s2)
    d_crit = (v_max * v_max) / a
    if d <= d_crit:
        return 2.0 * math.sqrt(d / a)
    return (d / v_max) + (v_max / a)


def _simulate_stop_times(
    start_floor: int,
    stops: list[int],
    elevator: Elevator,
    *,
    extra_boarding_indices: set[int] | None = None,
) -> list[float]:
    """Return cumulative door-open arrival times (seconds from now) for each stop."""
    times: list[float] = []
    t = 0.0
    cur = start_floor
    door_open = float(elevator.door_open_s)
    door_close = float(elevator.door_close_s)
    board_mean = float(elevator.boarding_time_s.mean)

    for idx, stop in enumerate(stops):
        t += _estimate_travel_s(stop - cur, elevator) + door_open
        times.append(t)
        # Estimate one boarding/alighting action per stop (+1 if shared with new passenger)
        actions = 1 + (1 if extra_boarding_indices and idx in extra_boarding_indices else 0)
        t += actions * board_mean + door_close
        cur = stop
    return times


class SmartDestinationDispatchAllocator(BaseAllocator):
    """Minimizes total journey time (DROPOFF - ASSIGN) via Trajectory Insertion Cost."""

    ALGORITHM_KEY = "smart_dd"
    ALGORITHM_NAME = "Smart DD (Trajectory Cost)"

    def __init__(
        self,
        *,
        full_capacity_penalty_s: float = 500.0,
        load_pressure_threshold: float = 0.7,
        load_pressure_weight_s: float = 15.0,
        assumed_person_weight_kg: float = 75.0,
    ) -> None:
        super().__init__()
        if not _is_finite_number(full_capacity_penalty_s) or full_capacity_penalty_s < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.full_capacity_penalty_s must be >= 0"
            )
        if not _is_finite_number(load_pressure_threshold) or not (
            0.0 <= load_pressure_threshold <= 1.0
        ):
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.load_pressure_threshold must be in [0.0, 1.0]"
            )
        if not _is_finite_number(load_pressure_weight_s) or load_pressure_weight_s < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.load_pressure_weight_s must be >= 0"
            )
        if not _is_finite_number(assumed_person_weight_kg) or assumed_person_weight_kg <= 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.assumed_person_weight_kg must be > 0"
            )
        self.full_capacity_penalty_s = float(full_capacity_penalty_s)
        self.load_pressure_threshold = float(load_pressure_threshold)
        self.load_pressure_weight_s = float(load_pressure_weight_s)
        self.assumed_person_weight_kg = float(assumed_person_weight_kg)

    def _capacity_penalty(
        self, elev: Elevator, pending: int, persons: int, load_kg: float
    ) -> float:
        eff_persons = persons + pending
        eff_load = load_kg + pending * self.assumed_person_weight_kg

        if eff_persons >= elev.max_persons or eff_load + self.assumed_person_weight_kg > elev.max_weight_kg:
            return self.full_capacity_penalty_s + (eff_persons - elev.max_persons + 1) * 20.0

        ratio = max(
            eff_persons / elev.max_persons,
            eff_load / elev.max_weight_kg,
        )
        if ratio <= self.load_pressure_threshold:
            return 0.0
        return (ratio - self.load_pressure_threshold) * self.load_pressure_weight_s

    def _score_candidate(self, elev: Elevator, request: Request) -> tuple[float, int]:
        st = self._states[elev.id]
        old_queue = list(st.queue)
        new_queue, idx_src, idx_dst = insert_look_stops(
            st.floor, old_queue, request.src, request.dst
        )

        old_times = _simulate_stop_times(st.floor, old_queue, elev)
        old_arrival_by_stop: dict[int, float] = {}
        for stop, t_val in zip(old_queue, old_times):
            old_arrival_by_stop.setdefault(stop, t_val)

        new_times = _simulate_stop_times(
            st.floor,
            new_queue,
            elev,
            extra_boarding_indices={idx_src, idx_dst},
        )
        new_arrival_by_stop: dict[int, float] = {}
        for stop, t_val in zip(new_queue, new_times):
            new_arrival_by_stop.setdefault(stop, t_val)

        new_passenger_journey_s = new_times[idx_dst]
        marginal_delay_s = sum(
            max(0.0, new_arrival_by_stop[stop] - old_arrival_by_stop[stop])
            for stop in old_arrival_by_stop
        )

        penalty = self._capacity_penalty(
            elev,
            self._pending_counts.get(elev.id, 0),
            self._safe_persons(st),
            self._safe_load_kg(st),
        )
        shared_bonus_s = (4.0 if request.src in old_queue else 0.0) + (
            4.0 if request.dst in old_queue else 0.0
        )
        total_cost = (
            new_passenger_journey_s + 0.15 * marginal_delay_s + penalty - shared_bonus_s
        )
        return (total_cost, len(old_queue))

    def _choose_elevator(self, request: Request, eligible: list[Elevator]) -> Elevator:
        def _key(item: tuple[int, Elevator]) -> tuple[float, int, int]:
            idx, elev = item
            cost, q_len = self._score_candidate(elev, request)
            return (cost, q_len, idx)

        _idx, chosen = min(enumerate(eligible), key=_key)
        return chosen

"""Smart Destination-Dispatch (Passenger-Level Trajectory Cost) allocator."""

from __future__ import annotations

import math
from collections import deque

from smart_elevator.allocator.base import BaseAllocator, _infer_direction
from smart_elevator.contract import (
    ContractValidationError,
    Elevator,
    ElevatorState,
    Request,
    SimulationConfig,
)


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


def _pick_look_next(stops: set[int], cur: int, direction: int) -> tuple[int, int]:
    """Select the next LOOK stop and updated direction from `stops`."""
    if direction > 0:
        ahead = [f for f in stops if f >= cur]
        if ahead:
            nxt = min(ahead)
            return nxt, (1 if nxt > cur else direction)
        return max(stops), -1
    if direction < 0:
        ahead = [f for f in stops if f <= cur]
        if ahead:
            nxt = max(ahead)
            return nxt, (-1 if nxt < cur else direction)
        return min(stops), 1
    nxt = min(stops, key=lambda f: (abs(f - cur), f))
    new_dir = 1 if nxt > cur else (-1 if nxt < cur else 0)
    return nxt, new_dir


class SmartDestinationDispatchAllocator(BaseAllocator):
    """Minimizes total journey time (DROPOFF - ASSIGN) via passenger-level trajectory simulation."""

    ALGORITHM_KEY = "smart_dd"
    ALGORITHM_NAME = "Smart DD (Trajectory Cost)"

    def __init__(
        self,
        *,
        full_capacity_penalty_s: float = 500.0,
        load_pressure_threshold: float = 0.7,
        load_pressure_weight_s: float = 15.0,
        assumed_person_weight_kg: float = 75.0,
        marginal_delay_weight: float = 0.40,
        makespan_weight: float = 0.35,
        up_peak_sector_penalty_s: float = 300.0,
        down_peak_sector_penalty_s: float = 300.0,
        zone_scarcity_weight_s: float = 12.0,
        weight_safety_factor: float = 1.05,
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
        if not _is_finite_number(marginal_delay_weight) or marginal_delay_weight < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.marginal_delay_weight must be >= 0"
            )
        if not _is_finite_number(makespan_weight) or makespan_weight < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.makespan_weight must be >= 0"
            )
        if not _is_finite_number(up_peak_sector_penalty_s) or up_peak_sector_penalty_s < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.up_peak_sector_penalty_s must be >= 0"
            )
        if not _is_finite_number(down_peak_sector_penalty_s) or down_peak_sector_penalty_s < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.down_peak_sector_penalty_s must be >= 0"
            )
        if not _is_finite_number(zone_scarcity_weight_s) or zone_scarcity_weight_s < 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.zone_scarcity_weight_s must be >= 0"
            )
        if not _is_finite_number(weight_safety_factor) or weight_safety_factor <= 0:
            raise ContractValidationError(
                "SmartDestinationDispatchAllocator.weight_safety_factor must be > 0"
            )

        self.full_capacity_penalty_s = float(full_capacity_penalty_s)
        self.load_pressure_threshold = float(load_pressure_threshold)
        self.load_pressure_weight_s = float(load_pressure_weight_s)
        self.assumed_person_weight_kg = float(assumed_person_weight_kg)
        self.marginal_delay_weight = float(marginal_delay_weight)
        self.makespan_weight = float(makespan_weight)
        self.up_peak_sector_penalty_s = float(up_peak_sector_penalty_s)
        self.down_peak_sector_penalty_s = float(down_peak_sector_penalty_s)
        self.zone_scarcity_weight_s = float(zone_scarcity_weight_s)
        self.weight_safety_factor = float(weight_safety_factor)

        self._waiting: dict[str, list[tuple[int, int]]] = {}
        self._onboard_dsts: dict[str, list[int]] = {}
        self._prev_state: dict[str, ElevatorState] = {}
        self._served_bounds: dict[str, tuple[int, int]] = {}
        self._exclusive_ratios: dict[str, float] = {}
        self._recent_reqs: deque[tuple[float, int, int]] = deque()
        self._window_s: float = 20.0

    def init(self, config: SimulationConfig) -> None:
        """Initialize allocator state and precompute building floor coverage metadata."""
        super().init(config)
        self._waiting = {e.id: [] for e in config.building.elevators}
        self._onboard_dsts = {e.id: [] for e in config.building.elevators}
        self._prev_state = {}
        self._recent_reqs = deque()

        served_sets = {e.id: e.served_floors() for e in config.building.elevators}
        self._served_bounds = {eid: (min(fs), max(fs)) for eid, fs in served_sets.items()}
        floor_car_count: dict[int, int] = {}
        for fs in served_sets.values():
            for f in fs:
                floor_car_count[f] = floor_car_count.get(f, 0) + 1
        self._exclusive_ratios = {
            eid: sum(1 for f in fs if floor_car_count[f] == 1) / max(1, len(fs))
            for eid, fs in served_sets.items()
        }

    def update_state(self, state: ElevatorState) -> None:
        """Reconcile live telemetry while preserving unassigned/waiting passenger tracking."""
        prev = self._prev_state.get(state.elevator_id)
        super().update_state(state)
        eid = state.elevator_id
        q_set = set(state.queue)

        prev_q_first = prev.queue[0] if (prev and prev.queue) else None
        cur_q_first = state.queue[0] if state.queue else None
        serviced_floors: set[int] = set()
        if prev is not None:
            for f in prev.queue:
                if f not in q_set:
                    serviced_floors.add(f)
            if prev_q_first == prev.floor and cur_q_first != prev.floor:
                serviced_floors.add(prev.floor)
            if (
                prev_q_first is not None
                and cur_q_first != prev_q_first
                and prev.floor != state.floor
            ):
                lo, hi = min(prev.floor, state.floor), max(prev.floor, state.floor)
                if lo <= prev_q_first <= hi:
                    serviced_floors.add(prev_q_first)

        onboard = [
            d
            for d in self._onboard_dsts.get(eid, [])
            if d in q_set and d not in serviced_floors
        ]
        still_waiting: list[tuple[int, int]] = []
        possibly_boarded_dsts: list[int] = []
        for s, d in self._waiting.get(eid, []):
            if s in serviced_floors or s not in q_set:
                if d in q_set:
                    possibly_boarded_dsts.append(d)
            else:
                still_waiting.append((s, d))

        onboard.extend(possibly_boarded_dsts)
        if state.persons is not None:
            actual_persons = self._safe_persons(state)
            if len(onboard) > actual_persons:
                onboard = onboard[-actual_persons:] if actual_persons > 0 else []
            elif len(onboard) < actual_persons and state.queue:
                missing = actual_persons - len(onboard)
                for i in range(missing):
                    onboard.append(state.queue[i % len(state.queue)])
        else:
            elev_spec = self._require_initialized().building.get_elevator(eid)
            if elev_spec is not None and len(onboard) > elev_spec.max_persons:
                onboard = onboard[-elev_spec.max_persons :]

        self._waiting[eid] = still_waiting
        self._onboard_dsts[eid] = onboard
        self._pending_counts[eid] = len(still_waiting)
        self._prev_state[eid] = state.model_copy(update={"queue": list(state.queue)})

    def _record_assignment(self, elevator: Elevator, request: Request) -> None:
        super()._record_assignment(elevator, request)
        self._waiting.setdefault(elevator.id, []).append((request.src, request.dst))
        self._pending_counts[elevator.id] = len(self._waiting[elevator.id])
        req_t = float(request.time_s)
        self._recent_reqs.append((req_t, request.src, request.dst))
        cutoff = req_t - self._window_s
        while self._recent_reqs and self._recent_reqs[0][0] < cutoff:
            self._recent_reqs.popleft()

    def _detect_peak_regime(
        self, request: Request, eligible: list[Elevator]
    ) -> tuple[str, float]:
        """Detect concentrated up-peak or down-peak bursts and return (regime, intensity)."""
        if len(eligible) < 2:
            return ("normal", 0.0)
        now = float(request.time_s)
        cutoff = now - self._window_s
        recent = [(t, s, d) for (t, s, d) in self._recent_reqs if t >= cutoff]
        recent.append((now, request.src, request.dst))
        n = len(recent)
        if n < 4:
            return ("normal", 0.0)

        elapsed = max(3.0, now - recent[0][0])
        rate_per_car_s = (n / elapsed) / len(eligible)
        req_up = request.dst > request.src

        same_src = sum(
            1 for _, s, d in recent if s == request.src and (d > s) == req_up
        )
        if (
            self.up_peak_sector_penalty_s > 0.0
            and same_src / n >= 0.70
            and rate_per_car_s >= 0.22
            and len({d for _, s, d in recent if s == request.src}) >= 3
        ):
            return ("up_peak", min(1.0, (rate_per_car_s - 0.18) / 0.25))

        same_dst = sum(
            1 for _, s, d in recent if d == request.dst and (d > s) == req_up
        )
        if (
            self.down_peak_sector_penalty_s > 0.0
            and same_dst / n >= 0.70
            and rate_per_car_s >= 0.22
            and len({s for _, s, d in recent if d == request.dst}) >= 3
        ):
            return ("down_peak", min(1.0, (rate_per_car_s - 0.18) / 0.25))

        return ("normal", 0.0)

    def _sector_target_rank(
        self, eligible: list[Elevator], key_floor: int, anchor_floor: int
    ) -> dict[str, float]:
        """Compute sector mismatch distance per eligible elevator for destination `key_floor`."""
        ordered = sorted(
            eligible,
            key=lambda e: (
                self._served_bounds[e.id][0],
                self._served_bounds[e.id][1],
                float(e.max_speed_floors_per_s),
                e.id,
            ),
        )
        n = len(ordered)
        all_lo = min(self._served_bounds[e.id][0] for e in ordered)
        all_hi = max(self._served_bounds[e.id][1] for e in ordered)
        if key_floor > anchor_floor:
            lo, hi = anchor_floor + 1, all_hi
        else:
            lo, hi = all_lo, anchor_floor - 1
        span = max(1, hi - lo + 1)
        pos = max(0.0, min(0.9999, (key_floor - lo) / span))
        target_idx = pos * n
        mismatches: dict[str, float] = {}
        for i, e in enumerate(ordered):
            if i <= target_idx < i + 1:
                mismatches[e.id] = 0.0
            else:
                dist = min(abs(target_idx - i), abs(target_idx - (i + 1)))
                mismatches[e.id] = 1.0 + dist
        return mismatches

    def _simulate_trajectory(
        self,
        elev: Elevator,
        st: ElevatorState,
        onboard_dsts: list[int],
        waiting: list[tuple[int, int]],
        new_req: tuple[int, int] | None = None,
    ) -> tuple[float, float, float, int, int, float]:
        """Simulate multi-wave LOOK execution with per-passenger dropoff times and capacity."""
        v_onboard: list[tuple[int, bool]] = [(d, False) for d in onboard_dsts]
        v_waiting: list[tuple[int, int, bool]] = [(s, d, False) for s, d in waiting]
        if new_req is not None:
            v_waiting.append((new_req[0], new_req[1], True))

        tracked_stops = (
            {d for d, _ in v_onboard}
            | {s for s, _, _ in v_waiting}
            | {d for _, d, _ in v_waiting}
        )
        ghost_stops = [f for f in st.queue if f not in tracked_stops]

        if not v_onboard and not v_waiting and not ghost_stops:
            return (0.0, 0.0, 0.0, 0, 0, 0.0)

        v_floor = st.floor
        v_dir = _infer_direction(st.floor, st.queue)
        t = 0.0
        door_open = float(elev.door_open_s)
        door_close = float(elev.door_close_s)
        board_mean = float(elev.boarding_time_s.mean)
        person_w = self.assumed_person_weight_kg * self.weight_safety_factor

        cur_load_kg = self._safe_load_kg(st)
        if cur_load_kg <= 0.0 and v_onboard:
            cur_load_kg = len(v_onboard) * person_w
        avg_onboard_w = (cur_load_kg / len(v_onboard)) if v_onboard else person_w

        sum_existing = 0.0
        new_req_dropoff = 0.0
        overflow_count = 0
        max_occ = len(v_onboard)
        max_load = cur_load_kg

        locked: int | None = (
            st.queue[0] if (st.queue and st.queue[0] != st.floor) else None
        )

        max_steps = (len(v_onboard) + len(v_waiting) + len(ghost_stops)) * 2 + 8
        for step in range(max_steps):
            if not v_onboard and not v_waiting and not ghost_stops:
                break

            if step == 0 and locked is not None:
                nxt = locked
                v_dir = 1 if nxt > v_floor else (-1 if nxt < v_floor else v_dir)
            else:
                stops: set[int] = {d for d, _ in v_onboard}
                stops.update(ghost_stops)
                if len(v_onboard) < elev.max_persons:
                    for s, _, _ in v_waiting:
                        stops.add(s)
                if not stops:
                    stops = {s for s, _, _ in v_waiting}
                nxt, v_dir = _pick_look_next(stops, v_floor, v_dir)

            t += _estimate_travel_s(nxt - v_floor, elev) + door_open
            v_floor = nxt

            actions = 0
            remaining_onboard: list[tuple[int, bool]] = []
            alighted = 0
            for d, is_new in v_onboard:
                if d == nxt:
                    alighted += 1
                    actions += 1
                    if is_new:
                        new_req_dropoff = t
                    else:
                        sum_existing += t
                else:
                    remaining_onboard.append((d, is_new))
            v_onboard = remaining_onboard
            if alighted > 0:
                cur_load_kg = max(0.0, cur_load_kg - alighted * avg_onboard_w)
                if not v_onboard:
                    cur_load_kg = 0.0

            if nxt in ghost_stops:
                ghost_stops = [f for f in ghost_stops if f != nxt]
                if actions == 0:
                    actions += 1

            remaining_waiting: list[tuple[int, int, bool]] = []
            for s, d, is_new in v_waiting:
                if s == nxt:
                    can_fit = len(v_onboard) + 1 <= elev.max_persons and (
                        len(v_onboard) == 0
                        or cur_load_kg + person_w <= elev.max_weight_kg
                    )
                    if can_fit:
                        v_onboard.append((d, is_new))
                        cur_load_kg += person_w
                        actions += 1
                    else:
                        overflow_count += 1
                        remaining_waiting.append((s, d, is_new))
                else:
                    remaining_waiting.append((s, d, is_new))
            v_waiting = remaining_waiting

            max_occ = max(max_occ, len(v_onboard))
            max_load = max(max_load, cur_load_kg)

            t += actions * board_mean + door_close

        if new_req is not None and new_req_dropoff == 0.0:
            new_req_dropoff = t
        return (sum_existing, new_req_dropoff, t, overflow_count, max_occ, max_load)

    def _score_candidate(
        self,
        elev: Elevator,
        request: Request,
        *,
        sector_cost: float = 0.0,
        zone_cost: float = 0.0,
        capacity_penalty_s: float | None = None,
    ) -> tuple[float, int]:
        st = self._states[elev.id]
        onboard_dsts = self._onboard_dsts.get(elev.id, [])
        waiting = self._waiting.get(elev.id, [])

        old_sum, _, old_end, old_ovf, _, _ = self._simulate_trajectory(
            elev, st, onboard_dsts, waiting, new_req=None
        )
        new_sum, new_journey, new_end, new_ovf, max_occ, max_load = (
            self._simulate_trajectory(
                elev, st, onboard_dsts, waiting, new_req=(request.src, request.dst)
            )
        )

        marginal_delay = max(0.0, new_sum - old_sum)
        delta_makespan = max(0.0, new_end - old_end)

        cap_pen = (
            self.full_capacity_penalty_s
            if capacity_penalty_s is None
            else capacity_penalty_s
        )
        added_ovf = max(0, new_ovf - old_ovf)
        if added_ovf > 0:
            penalty = cap_pen + new_ovf * 10.0
        else:
            ratio = max(max_occ / elev.max_persons, max_load / elev.max_weight_kg)
            if ratio <= self.load_pressure_threshold:
                penalty = 0.0
            else:
                penalty = (
                    ratio - self.load_pressure_threshold
                ) * self.load_pressure_weight_s

        total_cost = (
            new_journey
            + self.marginal_delay_weight * marginal_delay
            + self.makespan_weight * delta_makespan
            + penalty
            + sector_cost
            + zone_cost
        )
        return (total_cost, len(st.queue))

    def _choose_elevator(self, request: Request, eligible: list[Elevator]) -> Elevator:
        regime, intensity = self._detect_peak_regime(request, eligible)
        if regime == "up_peak":
            sector_mismatches = self._sector_target_rank(
                eligible, request.dst, request.src
            )
            sector_scale = self.up_peak_sector_penalty_s * intensity
        elif regime == "down_peak":
            sector_mismatches = self._sector_target_rank(
                eligible, request.src, request.dst
            )
            sector_scale = self.down_peak_sector_penalty_s * intensity
        else:
            sector_mismatches = {}
            sector_scale = 0.0

        eff_cap_pen = self.full_capacity_penalty_s * (1.0 - 0.8 * intensity)
        n_elig = len(eligible)

        def _key(item: tuple[int, Elevator]) -> tuple[float, int, int]:
            idx, elev = item
            sector_cost = sector_scale * sector_mismatches.get(elev.id, 0.0)
            zone_cost = (
                self.zone_scarcity_weight_s * self._exclusive_ratios.get(elev.id, 0.0)
                if n_elig > 1
                else 0.0
            )
            cost, q_len = self._score_candidate(
                elev,
                request,
                sector_cost=sector_cost,
                zone_cost=zone_cost,
                capacity_penalty_s=eff_cap_pen,
            )
            return (cost, q_len, idx)

        _idx, chosen = min(enumerate(eligible), key=_key)
        return chosen

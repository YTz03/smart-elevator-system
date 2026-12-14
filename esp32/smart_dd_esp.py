"""Zero-dependency MicroPython port of Smart Destination-Dispatch (smart_dd).

Runs on ESP32-C6 MicroPython and CPython alike using only built-in `math`,
plain dicts, lists, and sets. Produces identical allocations to
`smart_elevator.allocator.algorithms.smart_dd.SmartDestinationDispatchAllocator`.
"""

import math


def _is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _expand_floors(floors):
    if isinstance(floors, dict):
        return set(range(int(floors["min"]), int(floors["max"]) + 1))
    return {int(f) for f in floors}


def _infer_direction(floor, queue):
    if not queue:
        return 0
    if queue[0] > floor:
        return 1
    if queue[0] < floor:
        return -1
    return 0


def _insert_look_stops(cur_floor, queue, src, dst):
    """Insert (src, dst) into `queue` in directional LOOK order (src before dst)."""
    if not queue:
        return ([src, dst], 0, 1)

    locked = queue[0]
    remaining = list(queue[1:])
    direction = _infer_direction(cur_floor, queue)

    stops = set(remaining)
    stops.add(src)

    ordered = [locked]
    v_floor = locked
    v_dir = direction if direction != 0 else (1 if dst > src else -1)

    idx_src = 0 if locked == src else -1
    idx_dst = -1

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


def _estimate_travel_s(distance_floors, elev):
    d = abs(distance_floors)
    if d == 0:
        return 0.0
    v_max = float(elev["max_speed_floors_per_s"])
    a = float(elev["acceleration_floors_per_s2"])
    d_crit = (v_max * v_max) / a
    if d <= d_crit:
        return 2.0 * math.sqrt(d / a)
    return (d / v_max) + (v_max / a)


def _pick_look_next(stops, cur, direction):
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


class SmartDDEspAllocator:
    """Zero-dependency Smart Destination-Dispatch allocator for ESP32 MicroPython."""

    ALGORITHM_KEY = "smart_dd"
    ALGORITHM_NAME = "Smart DD (ESP32-C6)"

    def __init__(
        self,
        full_capacity_penalty_s=500.0,
        load_pressure_threshold=0.7,
        load_pressure_weight_s=15.0,
        assumed_person_weight_kg=75.0,
        marginal_delay_weight=0.40,
        makespan_weight=0.35,
        up_peak_sector_penalty_s=300.0,
        down_peak_sector_penalty_s=300.0,
        zone_scarcity_weight_s=12.0,
        weight_safety_factor=1.05,
    ):
        if not _is_finite_number(full_capacity_penalty_s) or full_capacity_penalty_s < 0:
            raise ValueError("full_capacity_penalty_s must be >= 0")
        if not _is_finite_number(load_pressure_threshold) or not (
            0.0 <= load_pressure_threshold <= 1.0
        ):
            raise ValueError("load_pressure_threshold must be in [0.0, 1.0]")
        if not _is_finite_number(load_pressure_weight_s) or load_pressure_weight_s < 0:
            raise ValueError("load_pressure_weight_s must be >= 0")
        if not _is_finite_number(assumed_person_weight_kg) or assumed_person_weight_kg <= 0:
            raise ValueError("assumed_person_weight_kg must be > 0")
        if not _is_finite_number(marginal_delay_weight) or marginal_delay_weight < 0:
            raise ValueError("marginal_delay_weight must be >= 0")
        if not _is_finite_number(makespan_weight) or makespan_weight < 0:
            raise ValueError("makespan_weight must be >= 0")
        if not _is_finite_number(up_peak_sector_penalty_s) or up_peak_sector_penalty_s < 0:
            raise ValueError("up_peak_sector_penalty_s must be >= 0")
        if not _is_finite_number(down_peak_sector_penalty_s) or down_peak_sector_penalty_s < 0:
            raise ValueError("down_peak_sector_penalty_s must be >= 0")
        if not _is_finite_number(zone_scarcity_weight_s) or zone_scarcity_weight_s < 0:
            raise ValueError("zone_scarcity_weight_s must be >= 0")
        if not _is_finite_number(weight_safety_factor) or weight_safety_factor <= 0:
            raise ValueError("weight_safety_factor must be > 0")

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

        self._config = None
        self._elevators = []
        self._elev_by_id = {}
        self._states = {}
        self._pending_counts = {}
        self._waiting = {}
        self._onboard_dsts = {}
        self._prev_state = {}
        self._served_floors = {}
        self._served_bounds = {}
        self._exclusive_ratios = {}
        self._recent_reqs = []
        self._window_s = 20.0

    def init(self, config_dict):
        self._config = config_dict
        building = config_dict["building"]
        self._elevators = list(building["elevators"])
        self._elev_by_id = {e["id"]: e for e in self._elevators}

        self._states = {}
        self._pending_counts = {}
        self._waiting = {}
        self._onboard_dsts = {}
        self._prev_state = {}
        self._recent_reqs = []
        self._served_floors = {}
        self._served_bounds = {}

        floor_car_count = {}
        for elev in self._elevators:
            eid = elev["id"]
            fs = _expand_floors(elev["floors"])
            self._served_floors[eid] = fs
            self._served_bounds[eid] = (min(fs), max(fs))
            for f in fs:
                floor_car_count[f] = floor_car_count.get(f, 0) + 1

            self._states[eid] = {
                "elevator_id": eid,
                "time_s": 0.0,
                "floor": int(elev["initial_floor"]),
                "queue": [],
                "persons": 0,
                "load_kg": 0.0,
            }
            self._pending_counts[eid] = 0
            self._waiting[eid] = []
            self._onboard_dsts[eid] = []

        self._exclusive_ratios = {}
        for eid, fs in self._served_floors.items():
            excl = sum(1 for f in fs if floor_car_count[f] == 1)
            self._exclusive_ratios[eid] = excl / max(1, len(fs))

    def _require_initialized(self):
        if self._config is None:
            raise ValueError("SmartDDEspAllocator must be initialized via init() before use")
        return self._config

    @staticmethod
    def _safe_persons(state):
        val = state.get("persons")
        return int(val) if val is not None else 0

    @staticmethod
    def _safe_load_kg(state):
        val = state.get("load_kg")
        return float(val) if val is not None else 0.0

    def update_state(self, state_dict):
        self._require_initialized()
        eid = state_dict["elevator_id"]
        if eid not in self._elev_by_id:
            raise ValueError(f"ElevatorState references unknown elevator_id '{eid}'")

        prev = self._prev_state.get(eid)
        cur_queue = list(state_dict.get("queue", []))
        cur_floor = int(state_dict["floor"])
        state_copy = {
            "elevator_id": eid,
            "time_s": float(state_dict["time_s"]),
            "floor": cur_floor,
            "queue": cur_queue,
            "persons": state_dict.get("persons"),
            "load_kg": state_dict.get("load_kg"),
        }
        self._states[eid] = state_copy
        self._pending_counts[eid] = 0

        q_set = set(cur_queue)
        prev_q_first = prev["queue"][0] if (prev and prev["queue"]) else None
        cur_q_first = cur_queue[0] if cur_queue else None
        serviced_floors = set()

        if prev is not None:
            for f in prev["queue"]:
                if f not in q_set:
                    serviced_floors.add(f)
            if prev_q_first == prev["floor"] and cur_q_first != prev["floor"]:
                serviced_floors.add(prev["floor"])
            if (
                prev_q_first is not None
                and cur_q_first != prev_q_first
                and prev["floor"] != cur_floor
            ):
                lo = min(prev["floor"], cur_floor)
                hi = max(prev["floor"], cur_floor)
                if lo <= prev_q_first <= hi:
                    serviced_floors.add(prev_q_first)

        onboard = [
            d
            for d in self._onboard_dsts.get(eid, [])
            if d in q_set and d not in serviced_floors
        ]
        still_waiting = []
        possibly_boarded_dsts = []
        for s, d in self._waiting.get(eid, []):
            if s in serviced_floors or s not in q_set:
                if d in q_set:
                    possibly_boarded_dsts.append(d)
            else:
                still_waiting.append((s, d))

        onboard.extend(possibly_boarded_dsts)
        if state_copy.get("persons") is not None:
            actual_persons = self._safe_persons(state_copy)
            if len(onboard) > actual_persons:
                onboard = onboard[-actual_persons:] if actual_persons > 0 else []
            elif len(onboard) < actual_persons and cur_queue:
                missing = actual_persons - len(onboard)
                for i in range(missing):
                    onboard.append(cur_queue[i % len(cur_queue)])
        else:
            max_p = int(self._elev_by_id[eid]["max_persons"])
            if len(onboard) > max_p:
                onboard = onboard[-max_p:]

        self._waiting[eid] = still_waiting
        self._onboard_dsts[eid] = onboard
        self._pending_counts[eid] = len(still_waiting)
        self._prev_state[eid] = {
            "floor": cur_floor,
            "queue": list(cur_queue),
        }

    def _record_assignment(self, elev, req):
        eid = elev["id"]
        st = self._states[eid]
        src = int(req["src"])
        dst = int(req["dst"])
        new_queue, _, _ = _insert_look_stops(st["floor"], list(st["queue"]), src, dst)
        st["queue"] = new_queue
        self._waiting.setdefault(eid, []).append((src, dst))
        self._pending_counts[eid] = len(self._waiting[eid])

        req_t = float(req["time_s"])
        self._recent_reqs.append((req_t, src, dst))
        cutoff = req_t - self._window_s
        while self._recent_reqs and self._recent_reqs[0][0] < cutoff:
            self._recent_reqs.pop(0)

    def _detect_peak_regime(self, req, eligible):
        if len(eligible) < 2:
            return ("normal", 0.0)
        now = float(req["time_s"])
        src = int(req["src"])
        dst = int(req["dst"])
        cutoff = now - self._window_s
        recent = [(t, s, d) for (t, s, d) in self._recent_reqs if t >= cutoff]
        recent.append((now, src, dst))
        n = len(recent)
        if n < 4:
            return ("normal", 0.0)

        elapsed = max(3.0, now - recent[0][0])
        rate_per_car_s = (n / elapsed) / len(eligible)
        req_up = dst > src

        same_src = sum(1 for _, s, d in recent if s == src and (d > s) == req_up)
        if (
            self.up_peak_sector_penalty_s > 0.0
            and same_src / n >= 0.70
            and rate_per_car_s >= 0.22
            and len({d for _, s, d in recent if s == src}) >= 3
        ):
            return ("up_peak", min(1.0, (rate_per_car_s - 0.18) / 0.25))

        same_dst = sum(1 for _, s, d in recent if d == dst and (d > s) == req_up)
        if (
            self.down_peak_sector_penalty_s > 0.0
            and same_dst / n >= 0.70
            and rate_per_car_s >= 0.22
            and len({s for _, s, d in recent if d == dst}) >= 3
        ):
            return ("down_peak", min(1.0, (rate_per_car_s - 0.18) / 0.25))

        return ("normal", 0.0)

    def _sector_target_rank(self, eligible, key_floor, anchor_floor):
        ordered = sorted(
            eligible,
            key=lambda e: (
                self._served_bounds[e["id"]][0],
                self._served_bounds[e["id"]][1],
                float(e["max_speed_floors_per_s"]),
                e["id"],
            ),
        )
        n = len(ordered)
        all_lo = min(self._served_bounds[e["id"]][0] for e in ordered)
        all_hi = max(self._served_bounds[e["id"]][1] for e in ordered)
        if key_floor > anchor_floor:
            lo, hi = anchor_floor + 1, all_hi
        else:
            lo, hi = all_lo, anchor_floor - 1
        span = max(1, hi - lo + 1)
        pos = max(0.0, min(0.9999, (key_floor - lo) / span))
        target_idx = pos * n
        mismatches = {}
        for i, e in enumerate(ordered):
            if i <= target_idx < i + 1:
                mismatches[e["id"]] = 0.0
            else:
                dist = min(abs(target_idx - i), abs(target_idx - (i + 1)))
                mismatches[e["id"]] = 1.0 + dist
        return mismatches

    def _simulate_trajectory(self, elev, st, onboard_dsts, waiting, new_req=None):
        v_onboard = [(d, False) for d in onboard_dsts]
        v_waiting = [(s, d, False) for s, d in waiting]
        if new_req is not None:
            v_waiting.append((new_req[0], new_req[1], True))

        tracked_stops = {d for d, _ in v_onboard}
        for s, d, _ in v_waiting:
            tracked_stops.add(s)
            tracked_stops.add(d)
        ghost_stops = [f for f in st["queue"] if f not in tracked_stops]

        if not v_onboard and not v_waiting and not ghost_stops:
            return (0.0, 0.0, 0.0, 0, 0, 0.0)

        v_floor = st["floor"]
        v_dir = _infer_direction(st["floor"], st["queue"])
        t = 0.0
        door_open = float(elev["door_open_s"])
        door_close = float(elev["door_close_s"])
        board_mean = float(elev["boarding_time_s"]["mean"])
        max_persons = int(elev["max_persons"])
        max_weight_kg = float(elev["max_weight_kg"])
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

        locked = st["queue"][0] if (st["queue"] and st["queue"][0] != st["floor"]) else None

        max_steps = (len(v_onboard) + len(v_waiting) + len(ghost_stops)) * 2 + 8
        for step in range(max_steps):
            if not v_onboard and not v_waiting and not ghost_stops:
                break

            if step == 0 and locked is not None:
                nxt = locked
                v_dir = 1 if nxt > v_floor else (-1 if nxt < v_floor else v_dir)
            else:
                stops = {d for d, _ in v_onboard}
                stops.update(ghost_stops)
                if len(v_onboard) < max_persons:
                    for s, _, _ in v_waiting:
                        stops.add(s)
                if not stops:
                    stops = {s for s, _, _ in v_waiting}
                nxt, v_dir = _pick_look_next(stops, v_floor, v_dir)

            t += _estimate_travel_s(nxt - v_floor, elev) + door_open
            v_floor = nxt

            actions = 0
            remaining_onboard = []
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

            remaining_waiting = []
            for s, d, is_new in v_waiting:
                if s == nxt:
                    can_fit = len(v_onboard) + 1 <= max_persons and (
                        len(v_onboard) == 0 or cur_load_kg + person_w <= max_weight_kg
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
        elev,
        req,
        sector_cost=0.0,
        zone_cost=0.0,
        capacity_penalty_s=None,
    ):
        eid = elev["id"]
        st = self._states[eid]
        onboard_dsts = self._onboard_dsts.get(eid, [])
        waiting = self._waiting.get(eid, [])

        old_sum, _, old_end, old_ovf, _, _ = self._simulate_trajectory(
            elev, st, onboard_dsts, waiting, new_req=None
        )
        new_sum, new_journey, new_end, new_ovf, max_occ, max_load = (
            self._simulate_trajectory(
                elev, st, onboard_dsts, waiting, new_req=(int(req["src"]), int(req["dst"]))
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
            ratio = max(
                max_occ / int(elev["max_persons"]),
                max_load / float(elev["max_weight_kg"]),
            )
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
        return (total_cost, len(st["queue"]))

    def _choose_elevator(self, req, eligible):
        regime, intensity = self._detect_peak_regime(req, eligible)
        src = int(req["src"])
        dst = int(req["dst"])
        if regime == "up_peak":
            sector_mismatches = self._sector_target_rank(eligible, dst, src)
            sector_scale = self.up_peak_sector_penalty_s * intensity
        elif regime == "down_peak":
            sector_mismatches = self._sector_target_rank(eligible, src, dst)
            sector_scale = self.down_peak_sector_penalty_s * intensity
        else:
            sector_mismatches = {}
            sector_scale = 0.0

        eff_cap_pen = self.full_capacity_penalty_s * (1.0 - 0.8 * intensity)
        n_elig = len(eligible)

        def _key(item):
            idx, elev = item
            eid = elev["id"]
            sector_cost = sector_scale * sector_mismatches.get(eid, 0.0)
            zone_cost = (
                self.zone_scarcity_weight_s * self._exclusive_ratios.get(eid, 0.0)
                if n_elig > 1
                else 0.0
            )
            cost, q_len = self._score_candidate(
                elev,
                req,
                sector_cost=sector_cost,
                zone_cost=zone_cost,
                capacity_penalty_s=eff_cap_pen,
            )
            return (cost, q_len, idx)

        _idx, chosen = min(enumerate(eligible), key=_key)
        return chosen

    def allocate(self, req_dict):
        self._require_initialized()
        src = int(req_dict["src"])
        dst = int(req_dict["dst"])
        eligible = [
            e
            for e in self._elevators
            if src in self._served_floors[e["id"]] and dst in self._served_floors[e["id"]]
        ]
        if not eligible:
            req_id = req_dict["request_id"]
            raise ValueError(
                f"No elevator serves request '{req_id}' ({src} -> {dst})"
            )
        chosen = self._choose_elevator(req_dict, eligible)
        self._record_assignment(chosen, req_dict)
        return {
            "request_id": req_dict["request_id"],
            "elevator_id": chosen["id"],
        }

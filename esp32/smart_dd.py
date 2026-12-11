# Exact MicroPython port of src/smart_elevator/allocator/algorithms/smart_dd.py
# Produces identical allocation decisions to SmartDestinationDispatchAllocator on PC.

import math


def _expand_floors(floors):
    if isinstance(floors, dict):
        return set(range(int(floors["min"]), int(floors["max"]) + 1))
    return set(int(f) for f in floors)


def _infer_direction(floor, queue):
    if not queue:
        return 0
    if queue[0] > floor:
        return 1
    if queue[0] < floor:
        return -1
    return 0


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


class SmartDDAllocator:
    """Exact MicroPython port of SmartDestinationDispatchAllocator."""

    def __init__(self):
        self.full_capacity_penalty_s = 500.0
        self.load_pressure_threshold = 0.7
        self.load_pressure_weight_s = 15.0
        self.assumed_person_weight_kg = 75.0
        self.marginal_delay_weight = 0.40
        self.makespan_weight = 0.35
        self.up_peak_sector_penalty_s = 300.0
        self.down_peak_sector_penalty_s = 300.0
        self.zone_scarcity_weight_s = 12.0
        self.weight_safety_factor = 1.05

        self.elevators = []
        self._elev_by_id = {}
        self._served = {}
        self._states = {}
        self._waiting = {}
        self._onboard_dsts = {}
        self._prev_state = {}
        self._served_bounds = {}
        self._exclusive_ratios = {}
        self._recent_reqs = []
        self._window_s = 20.0

    def init(self, config):
        self.elevators = config["building"]["elevators"]
        self._elev_by_id = {e["id"]: e for e in self.elevators}
        self._served = {e["id"]: _expand_floors(e["floors"]) for e in self.elevators}
        self._states = {
            e["id"]: {
                "elevator_id": e["id"],
                "time_s": 0.0,
                "floor": int(e["initial_floor"]),
                "queue": [],
                "persons": None,
                "load_kg": None,
            }
            for e in self.elevators
        }
        self._waiting = {e["id"]: [] for e in self.elevators}
        self._onboard_dsts = {e["id"]: [] for e in self.elevators}
        self._prev_state = {}
        self._recent_reqs = []

        self._served_bounds = {
            eid: (min(fs), max(fs)) for eid, fs in self._served.items()
        }
        floor_car_count = {}
        for fs in self._served.values():
            for f in fs:
                floor_car_count[f] = floor_car_count.get(f, 0) + 1
        self._exclusive_ratios = {
            eid: sum(1 for f in fs if floor_car_count[f] == 1) / max(1, len(fs))
            for eid, fs in self._served.items()
        }

    def _safe_persons(self, st):
        p = st.get("persons")
        return max(0, int(p)) if p is not None else 0

    def _safe_load_kg(self, st):
        w = st.get("load_kg")
        return max(0.0, float(w)) if w is not None else 0.0

    def update_state(self, state):
        eid = state["elevator_id"]
        prev = self._prev_state.get(eid)
        q_list = [int(f) for f in state.get("queue", [])]
        st = {
            "elevator_id": eid,
            "time_s": float(state.get("time_s", 0.0)),
            "floor": int(state["floor"]),
            "queue": q_list,
            "persons": state.get("persons"),
            "load_kg": state.get("load_kg"),
        }
        self._states[eid] = st
        q_set = set(q_list)

        prev_q_first = prev["queue"][0] if (prev and prev["queue"]) else None
        cur_q_first = q_list[0] if q_list else None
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
                and prev["floor"] != st["floor"]
            ):
                lo = min(prev["floor"], st["floor"])
                hi = max(prev["floor"], st["floor"])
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
        if st["persons"] is not None:
            actual_persons = self._safe_persons(st)
            if len(onboard) > actual_persons:
                onboard = onboard[-actual_persons:] if actual_persons > 0 else []
            elif len(onboard) < actual_persons and q_list:
                missing = actual_persons - len(onboard)
                for i in range(missing):
                    onboard.append(q_list[i % len(q_list)])
        else:
            elev_spec = self._elev_by_id.get(eid)
            if elev_spec is not None and len(onboard) > int(elev_spec["max_persons"]):
                onboard = onboard[-int(elev_spec["max_persons"]):]

        self._waiting[eid] = still_waiting
        self._onboard_dsts[eid] = onboard
        self._prev_state[eid] = {
            "floor": st["floor"],
            "queue": list(q_list),
        }

    def _detect_peak_regime(self, req_time, src, dst, eligible):
        if len(eligible) < 2:
            return ("normal", 0.0)
        cutoff = req_time - self._window_s
        recent = [(t, s, d) for (t, s, d) in self._recent_reqs if t >= cutoff]
        recent.append((req_time, src, dst))
        n = len(recent)
        if n < 4:
            return ("normal", 0.0)

        elapsed = max(3.0, req_time - recent[0][0])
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

        tracked_stops = set()
        for d, _ in v_onboard:
            tracked_stops.add(d)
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
        person_w = self.assumed_person_weight_kg * self.weight_safety_factor
        max_persons = int(elev["max_persons"])
        max_weight_kg = float(elev["max_weight_kg"])

        cur_load_kg = self._safe_load_kg(st)
        if cur_load_kg <= 0.0 and v_onboard:
            cur_load_kg = len(v_onboard) * person_w
        avg_onboard_w = (cur_load_kg / len(v_onboard)) if v_onboard else person_w

        sum_existing = 0.0
        new_req_dropoff = 0.0
        overflow_count = 0
        max_occ = len(v_onboard)
        max_load = cur_load_kg

        locked = (
            st["queue"][0]
            if (st["queue"] and st["queue"][0] != st["floor"])
            else None
        )

        max_steps = (len(v_onboard) + len(v_waiting) + len(ghost_stops)) * 2 + 8
        for step in range(max_steps):
            if not v_onboard and not v_waiting and not ghost_stops:
                break

            if step == 0 and locked is not None:
                nxt = locked
                v_dir = 1 if nxt > v_floor else (-1 if nxt < v_floor else v_dir)
            else:
                stops = {d for d, _ in v_onboard}
                for gf in ghost_stops:
                    stops.add(gf)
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
                        len(v_onboard) == 0
                        or cur_load_kg + person_w <= max_weight_kg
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

            if len(v_onboard) > max_occ:
                max_occ = len(v_onboard)
            if cur_load_kg > max_load:
                max_load = cur_load_kg

            t += actions * board_mean + door_close

        if new_req is not None and new_req_dropoff == 0.0:
            new_req_dropoff = t
        return (sum_existing, new_req_dropoff, t, overflow_count, max_occ, max_load)

    def _score_candidate(self, elev, src, dst, sector_cost, zone_cost, cap_pen):
        eid = elev["id"]
        st = self._states[eid]
        onboard_dsts = self._onboard_dsts.get(eid, [])
        waiting = self._waiting.get(eid, [])

        old_sum, _, old_end, old_ovf, _, _ = self._simulate_trajectory(
            elev, st, onboard_dsts, waiting, None
        )
        new_sum, new_journey, new_end, new_ovf, max_occ, max_load = (
            self._simulate_trajectory(elev, st, onboard_dsts, waiting, (src, dst))
        )

        marginal_delay = max(0.0, new_sum - old_sum)
        delta_makespan = max(0.0, new_end - old_end)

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

    def allocate(self, req):
        req_id = req["request_id"]
        req_time = float(req.get("time_s", 0.0))
        src = int(req["src"])
        dst = int(req["dst"])

        eligible = [
            e
            for e in self.elevators
            if src in self._served[e["id"]] and dst in self._served[e["id"]]
        ]
        if not eligible:
            raise ValueError("No eligible elevator for request " + req_id)

        regime, intensity = self._detect_peak_regime(req_time, src, dst, eligible)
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

        best_key = None
        chosen = None
        for idx, elev in enumerate(eligible):
            eid = elev["id"]
            sector_cost = sector_scale * sector_mismatches.get(eid, 0.0)
            zone_cost = (
                self.zone_scarcity_weight_s * self._exclusive_ratios.get(eid, 0.0)
                if n_elig > 1
                else 0.0
            )
            cost, q_len = self._score_candidate(
                elev, src, dst, sector_cost, zone_cost, eff_cap_pen
            )
            key = (cost, q_len, idx)
            if best_key is None or key < best_key:
                best_key = key
                chosen = elev

        cid = chosen["id"]
        # Record assignment exactly like PC SmartDestinationDispatchAllocator
        q = self._states[cid]["queue"]
        if src not in q:
            q.append(src)
        if dst not in q:
            q.append(dst)
        self._waiting.setdefault(cid, []).append((src, dst))
        self._recent_reqs.append((req_time, src, dst))
        cutoff = req_time - self._window_s
        while self._recent_reqs and self._recent_reqs[0][0] < cutoff:
            self._recent_reqs.pop(0)

        return {"request_id": req_id, "elevator_id": cid}

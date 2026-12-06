"""Discrete-event building physics simulator strictly conforming to CONTRACT.md."""

from __future__ import annotations

import heapq
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from smart_elevator.contract import (
    AllocationError,
    ContractValidationError,
    OutputCsvRow,
    Request,
    SimulationConfig,
    SimulationMetrics,
    compute_metrics,
    validate_request_for_building,
    write_output_csv,
)
from smart_elevator.simulator.car import ElevatorCar, PassengerRecord, can_board
from smart_elevator.simulator.kinematics import travel_time_s
from smart_elevator.simulator.options import SimulatorOptions
from smart_elevator.simulator.protocol import (
    AllocatorProtocol,
    ValidatingAllocatorAdapter,
)

_PRIORITY_ARRIVE_FLOOR = 1
_PRIORITY_DOORS_OPENED = 2
_PRIORITY_DOORS_CLOSED = 3
_PRIORITY_REQUEST_ARRIVAL = 4

_EVENT_SORT_ORDER = {"ASSIGN": 0, "PICKUP": 1, "DROPOFF": 2}


@dataclass(frozen=True)
class SimulationResult:
    """Output bundle produced by a completed BuildingSimulator run."""

    events: list[OutputCsvRow]
    metrics: SimulationMetrics
    re_request_count: int


class BuildingSimulator:
    """Online discrete-event building simulator with exact CONTRACT.md physics."""

    def __init__(
        self,
        config: SimulationConfig,
        allocator: AllocatorProtocol,
        options: SimulatorOptions | None = None,
    ) -> None:
        self._config = config
        self._allocator = allocator
        self._options = options or SimulatorOptions()

    def _sample_weight_kg(self, rng: random.Random) -> float:
        spread = self._options.weight_spread_ratio
        factor = rng.uniform(1.0 - spread, 1.0 + spread)
        return round(self._options.avg_person_weight_kg * factor, 1)

    @staticmethod
    def _sample_boarding_s(rng: random.Random, car: ElevatorCar) -> float:
        bt = car.spec.boarding_time_s
        if bt.std <= 0:
            return float(bt.mean)
        return max(float(bt.min), rng.gauss(float(bt.mean), float(bt.std)))

    def run(self, requests: Sequence[Request]) -> SimulationResult:
        """Simulate `requests` online and return chronological events, metrics, and retry count."""
        seen_ids: set[str] = set()
        for req in requests:
            if req.request_id in seen_ids:
                raise ContractValidationError(
                    f"Duplicate request_id '{req.request_id}' in simulation input"
                )
            seen_ids.add(req.request_id)
            validate_request_for_building(req, self._config.building)

        rng = random.Random(self._config.seed)
        building_floors = self._config.building.all_floors()
        cars: dict[str, ElevatorCar] = {
            elev.id: ElevatorCar(spec=elev)
            for elev in self._config.building.elevators
        }

        adapter = ValidatingAllocatorAdapter(self._allocator)
        adapter.init(self._config)
        for car in cars.values():
            adapter.update_state(car.to_elevator_state(0.0, building_floors))

        sorted_requests = sorted(requests, key=lambda r: (r.time_s, r.request_id))
        heap: list[tuple[float, int, int, str, Any]] = []
        seq = 0

        def _push_event(time_s: float, priority: int, kind: str, payload: Any) -> None:
            nonlocal seq
            seq += 1
            heapq.heappush(heap, (time_s, priority, seq, kind, payload))

        for req in sorted_requests:
            passenger = PassengerRecord(
                base_request_id=req.request_id,
                request=req,
                weight_kg=self._sample_weight_kg(rng),
                retry_count=0,
            )
            _push_event(
                float(req.time_s),
                _PRIORITY_REQUEST_ARRIVAL,
                "REQUEST_ARRIVAL",
                passenger,
            )

        events: list[OutputCsvRow] = []
        re_request_count = 0

        def _start_leg_or_doors(car: ElevatorCar, target: int, now: float) -> None:
            if target == car.current_floor:
                car.status = "DOORS_OPENING"
                _push_event(
                    now + float(car.spec.door_open_s),
                    _PRIORITY_DOORS_OPENED,
                    "DOORS_OPENED",
                    car.spec.id,
                )
                return

            car.status = "MOVING"
            car.direction = 1 if target > car.current_floor else -1
            car.leg_start_floor = car.current_floor
            car.leg_target_floor = target
            car.leg_start_time = now
            car.leg_arrive_time = now + travel_time_s(target - car.current_floor, car.spec)
            _push_event(
                car.leg_arrive_time,
                _PRIORITY_ARRIVE_FLOOR,
                "ARRIVE_FLOOR",
                car.spec.id,
            )

        while heap:
            now, _prio, _seq, kind, payload = heapq.heappop(heap)

            if kind == "ARRIVE_FLOOR":
                car = cars[payload]
                car.current_floor = car.leg_target_floor
                car.status = "DOORS_OPENING"
                _push_event(
                    now + float(car.spec.door_open_s),
                    _PRIORITY_DOORS_OPENED,
                    "DOORS_OPENED",
                    car.spec.id,
                )

            elif kind == "DOORS_OPENED":
                car = cars[payload]
                door_open_t = round(now, 4)
                service_s = 0.0

                # 1. Alight all onboard passengers whose destination is current_floor
                alighting = [p for p in car.onboard if p.request.dst == car.current_floor]
                car.onboard = [p for p in car.onboard if p.request.dst != car.current_floor]
                for p in alighting:
                    events.append(
                        OutputCsvRow(
                            request_id=p.request.request_id,
                            time_s=door_open_t,
                            src=p.request.src,
                            dst=p.request.dst,
                            elevator_id=car.spec.id,
                            event="DROPOFF",
                            floor=car.current_floor,
                        )
                    )
                    service_s += self._sample_boarding_s(rng, car)

                # 2. Board waiting passengers at current_floor in arrival order
                at_floor = [p for p in car.waiting if p.request.src == car.current_floor]
                at_floor.sort(key=lambda p: (p.request.time_s, p.request.request_id))
                car.waiting = [p for p in car.waiting if p.request.src != car.current_floor]

                for p in at_floor:
                    if can_board(car.onboard, p, car.spec):
                        car.onboard.append(p)
                        events.append(
                            OutputCsvRow(
                                request_id=p.request.request_id,
                                time_s=door_open_t,
                                src=p.request.src,
                                dst=p.request.dst,
                                elevator_id=car.spec.id,
                                event="PICKUP",
                                floor=car.current_floor,
                            )
                        )
                        service_s += self._sample_boarding_s(rng, car)
                    else:
                        next_retry = p.retry_count + 1
                        if next_retry > self._options.max_re_requests_per_passenger:
                            raise AllocationError(
                                f"Passenger '{p.base_request_id}' exceeded "
                                f"max_re_requests_per_passenger ({self._options.max_re_requests_per_passenger})"
                            )
                        re_request_count += 1
                        retry_req = Request(
                            request_id=f"{p.base_request_id}_retry{next_retry}",
                            time_s=door_open_t,
                            src=p.request.src,
                            dst=p.request.dst,
                        )
                        retry_passenger = PassengerRecord(
                            base_request_id=p.base_request_id,
                            request=retry_req,
                            weight_kg=p.weight_kg,
                            retry_count=next_retry,
                        )
                        _push_event(
                            now,
                            _PRIORITY_REQUEST_ARRIVAL,
                            "REQUEST_ARRIVAL",
                            retry_passenger,
                        )

                car.status = "DOORS_CLOSING"
                _push_event(
                    now + service_s + float(car.spec.door_close_s),
                    _PRIORITY_DOORS_CLOSED,
                    "DOORS_CLOSED",
                    car.spec.id,
                )

            elif kind == "DOORS_CLOSED":
                car = cars[payload]
                target = car.next_target()
                if target is None:
                    car.status = "IDLE"
                    car.direction = 0
                else:
                    _start_leg_or_doors(car, target, now)

            elif kind == "REQUEST_ARRIVAL":
                passenger: PassengerRecord = payload
                req = passenger.request
                for car in cars.values():
                    adapter.update_state(car.to_elevator_state(now, building_floors))

                resp = adapter.allocate(req)
                events.append(
                    OutputCsvRow(
                        request_id=req.request_id,
                        time_s=round(float(req.time_s), 4),
                        src=req.src,
                        dst=req.dst,
                        elevator_id=resp.elevator_id,
                        event="ASSIGN",
                        floor=req.src,
                    )
                )

                assigned_car = cars[resp.elevator_id]
                assigned_car.waiting.append(passenger)
                if assigned_car.status == "IDLE":
                    target = assigned_car.next_target()
                    if target is not None:
                        _start_leg_or_doors(assigned_car, target, now)

        events.sort(
            key=lambda r: (r.time_s, r.request_id, _EVENT_SORT_ORDER[r.event])
        )
        metrics = compute_metrics(events)
        return SimulationResult(
            events=events,
            metrics=metrics,
            re_request_count=re_request_count,
        )

    def run_to_csv(
        self,
        requests: Sequence[Request],
        destination: Path | str | TextIO,
    ) -> SimulationResult:
        """Run the simulation and export `output.csv` via smart_elevator.contract."""
        result = self.run(requests)
        write_output_csv(result.events, destination)
        return result

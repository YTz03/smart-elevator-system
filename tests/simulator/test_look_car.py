"""Unit tests for ElevatorCar LOOK stop ordering and live telemetry projection."""

from __future__ import annotations

from smart_elevator.contract import BoardingTime, Elevator, Request
from smart_elevator.simulator import ElevatorCar, PassengerRecord, travel_time_s


def _make_car(floors: dict | list[int] | None = None, initial_floor: int = 2) -> ElevatorCar:
    elev = Elevator(
        id="E1",
        floors=floors if floors is not None else {"min": 0, "max": 15},
        initial_floor=initial_floor,
        max_weight_kg=1000,
        max_persons=10,
        door_open_s=1.0,
        door_close_s=1.0,
        max_speed_floors_per_s=2.0,
        acceleration_floors_per_s2=1.0,
        boarding_time_s=BoardingTime(mean=1.0, std=0.0, min=0.5),
    )
    return ElevatorCar(spec=elev)


def test_look_inserts_4_to_5_while_moving_2_to_3() -> None:
    """Moving 2->3 with [3, 5, 7], adding 4->5 produces [3, 4, 5, 7] (stops at 4 before 5)."""
    car = _make_car(initial_floor=2)
    car.status = "MOVING"
    car.direction = 1
    car.leg_start_floor = 2
    car.leg_target_floor = 3
    car.leg_start_time = 0.0
    car.leg_arrive_time = travel_time_s(1, car.spec)

    # Existing waiting/onboard passengers targeting 3, 5, 7
    car.onboard.append(
        PassengerRecord("R1", Request(request_id="R1", time_s=0.0, src=2, dst=5), 70.0)
    )
    car.onboard.append(
        PassengerRecord("R2", Request(request_id="R2", time_s=0.0, src=2, dst=7), 70.0)
    )
    car.waiting.append(
        PassengerRecord("R3", Request(request_id="R3", time_s=0.1, src=3, dst=5), 70.0)
    )
    assert car.projected_queue() == [3, 5, 7]

    # New request 4 -> 5 arrives mid-leg (2 -> 3)
    car.waiting.append(
        PassengerRecord("R4", Request(request_id="R4", time_s=0.5, src=4, dst=5), 70.0)
    )
    assert car.projected_queue() == [3, 4, 5, 7]

    # After arriving and boarding R3 at 3, next_target() is 4 (before 5)
    car.current_floor = 3
    car.waiting = [p for p in car.waiting if p.request.src != 3]
    car.status = "DOORS_CLOSING"
    assert car.next_target() == 4


def test_look_reverses_without_visiting_building_extremes() -> None:
    """LOOK reverses immediately after highest stop instead of going to floor 15."""
    car = _make_car(initial_floor=3)
    car.direction = 1
    car.onboard.append(
        PassengerRecord("R1", Request(request_id="R1", time_s=0.0, src=3, dst=7), 70.0)
    )
    car.waiting.append(
        PassengerRecord("R2", Request(request_id="R2", time_s=0.5, src=5, dst=1), 70.0)
    )
    assert car.projected_queue() == [5, 7, 1]


def test_express_car_mid_transit_reports_building_floor_and_served_queue() -> None:
    """Express elevator [0, 10..15] moving 0->15 reports passed building floors in ElevatorState."""
    car = _make_car(floors=[0, 10, 11, 12, 13, 14, 15], initial_floor=0)
    car.status = "MOVING"
    car.direction = 1
    car.leg_start_floor = 0
    car.leg_target_floor = 15
    car.leg_start_time = 0.0
    total = travel_time_s(15, car.spec)
    car.leg_arrive_time = total
    car.waiting.append(
        PassengerRecord("R1", Request(request_id="R1", time_s=0.0, src=15, dst=10), 70.0)
    )

    building_floors = frozenset(range(-2, 16))
    mid_state = car.to_elevator_state(total / 2.0, building_floors)
    assert 1 <= mid_state.floor <= 14
    assert mid_state.queue == [15, 10]

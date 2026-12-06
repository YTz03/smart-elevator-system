"""Unit tests for CONTRACT.md Section 7 symmetric kinematics."""

from __future__ import annotations

import math

import pytest

from smart_elevator.contract import BoardingTime, Elevator
from smart_elevator.simulator import position_at_time, travel_time_s


def _make_elevator(v_max: float = 2.0, a: float = 1.0) -> Elevator:
    return Elevator(
        id="E1",
        floors={"min": -2, "max": 20},
        initial_floor=0,
        max_weight_kg=1000,
        max_persons=10,
        door_open_s=2.0,
        door_close_s=2.0,
        max_speed_floors_per_s=v_max,
        acceleration_floors_per_s2=a,
        boarding_time_s=BoardingTime(mean=1.0, std=0.0, min=0.5),
    )


def test_travel_time_triangular_and_trapezoidal() -> None:
    """Verify exact CONTRACT.md formulas for zero, triangular, and trapezoidal trips."""
    elev = _make_elevator(v_max=2.0, a=1.0)  # d_crit = 4.0

    assert travel_time_s(0, elev) == 0.0
    # Triangular: d=2 < 4 -> 2 * sqrt(2 / 1)
    assert travel_time_s(2, elev) == pytest.approx(2.0 * math.sqrt(2.0))
    assert travel_time_s(-2, elev) == pytest.approx(2.0 * math.sqrt(2.0))
    # Boundary: d=4 == d_crit -> 2 * sqrt(4) = 4.0 == 4/2 + 2/1
    assert travel_time_s(4, elev) == pytest.approx(4.0)
    # Trapezoidal: d=10 > 4 -> 10/2 + 2/1 = 7.0
    assert travel_time_s(10, elev) == pytest.approx(7.0)


def test_position_at_time_symmetry_and_bounds() -> None:
    """Mid-leg position is monotonic, symmetric, and clamped at endpoints."""
    elev = _make_elevator(v_max=2.0, a=1.0)
    total = travel_time_s(10, elev)  # 7.0s

    assert position_at_time(0, 10, -1.0, elev) == 0.0
    assert position_at_time(0, 10, 0.0, elev) == 0.0
    assert position_at_time(0, 10, total / 2.0, elev) == pytest.approx(5.0)
    assert position_at_time(0, 10, total, elev) == 10.0
    assert position_at_time(0, 10, total + 5.0, elev) == 10.0

    # Downward triangular leg
    tri_total = travel_time_s(2, elev)
    assert position_at_time(5, 3, tri_total / 2.0, elev) == pytest.approx(4.0)
    assert position_at_time(5, 3, tri_total, elev) == 3.0

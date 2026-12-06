"""Exact symmetric constant-acceleration/deceleration kinematics (CONTRACT.md Section 7)."""

from __future__ import annotations

import math

from smart_elevator.contract import Elevator


def travel_time_s(distance_floors: int, elevator: Elevator) -> float:
    """Compute exact travel time (seconds) between floors for `elevator`.

    - Triangular profile (d <= v_max^2 / a): 2 * sqrt(d / a)
    - Trapezoidal profile (d > v_max^2 / a): d / v_max + v_max / a
    """
    d = abs(distance_floors)
    if d == 0:
        return 0.0
    v_max = float(elevator.max_speed_floors_per_s)
    a = float(elevator.acceleration_floors_per_s2)
    d_crit = (v_max * v_max) / a
    if d <= d_crit:
        return 2.0 * math.sqrt(d / a)
    return (d / v_max) + (v_max / a)


def position_at_time(
    start_floor: int,
    target_floor: int,
    elapsed_s: float,
    elevator: Elevator,
) -> float:
    """Compute continuous fractional floor position after `elapsed_s` along a leg."""
    delta = target_floor - start_floor
    if delta == 0 or elapsed_s <= 0.0:
        return float(start_floor)

    d = abs(delta)
    sign = 1.0 if delta > 0 else -1.0
    total_t = travel_time_s(d, elevator)
    if elapsed_s >= total_t:
        return float(target_floor)

    v_max = float(elevator.max_speed_floors_per_s)
    a = float(elevator.acceleration_floors_per_s2)
    d_crit = (v_max * v_max) / a

    if d <= d_crit:
        t_half = total_t / 2.0
        if elapsed_s <= t_half:
            traveled = 0.5 * a * elapsed_s * elapsed_s
        else:
            rem = total_t - elapsed_s
            traveled = d - 0.5 * a * rem * rem
    else:
        t_acc = v_max / a
        d_acc = 0.5 * a * t_acc * t_acc
        if elapsed_s <= t_acc:
            traveled = 0.5 * a * elapsed_s * elapsed_s
        elif elapsed_s <= total_t - t_acc:
            traveled = d_acc + v_max * (elapsed_s - t_acc)
        else:
            rem = total_t - elapsed_s
            traveled = d - 0.5 * a * rem * rem

    return start_floor + sign * traveled

"""SCAN (Directional Nearest-Car) baseline elevator allocation algorithm."""

from __future__ import annotations

from smart_elevator.allocator.base import BaseAllocator, _infer_direction
from smart_elevator.contract import Elevator, Request


class SCANAllocator(BaseAllocator):
    """Assigns each request to the eligible elevator reaching `src` soonest along its sweep."""

    ALGORITHM_KEY = "scan"
    ALGORITHM_NAME = "SCAN (Directional Nearest-Car)"

    def _directional_distance(self, floor: int, queue: list[int], request: Request) -> int:
        elev_dir = _infer_direction(floor, queue)
        req_dir = 1 if request.dst > request.src else -1

        if elev_dir == 0:
            return abs(floor - request.src)

        if elev_dir > 0:
            if request.src >= floor:
                bonus = 0 if req_dir > 0 else 2
                return (request.src - floor) + bonus
            extreme = max(queue)
            return (extreme - floor) + abs(extreme - request.src)

        # elev_dir < 0
        if request.src <= floor:
            bonus = 0 if req_dir < 0 else 2
            return (floor - request.src) + bonus
        extreme = min(queue)
        return (floor - extreme) + abs(request.src - extreme)

    def _choose_elevator(self, request: Request, eligible: list[Elevator]) -> Elevator:
        def _score(item: tuple[int, Elevator]) -> tuple[int, int, int]:
            idx, elev = item
            st = self._states[elev.id]
            dist = self._directional_distance(st.floor, st.queue, request)
            return (dist, len(st.queue), idx)

        _idx, chosen = min(enumerate(eligible), key=_score)
        return chosen

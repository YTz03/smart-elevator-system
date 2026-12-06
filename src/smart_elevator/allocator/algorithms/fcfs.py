"""FCFS (Shortest Queue) baseline elevator allocation algorithm."""

from __future__ import annotations

from smart_elevator.allocator.base import BaseAllocator
from smart_elevator.contract import Elevator, Request


class FCFSAllocator(BaseAllocator):
    """Assigns each request to the eligible elevator with the shortest active queue."""

    ALGORITHM_KEY = "fcfs"
    ALGORITHM_NAME = "FCFS (Shortest Queue)"

    def _choose_elevator(self, request: Request, eligible: list[Elevator]) -> Elevator:
        def _score(item: tuple[int, Elevator]) -> tuple[int, int, int]:
            idx, elev = item
            st = self._states[elev.id]
            return (len(st.queue), abs(st.floor - request.src), idx)

        _idx, chosen = min(enumerate(eligible), key=_score)
        return chosen

    def _record_assignment(self, elevator: Elevator, request: Request) -> None:
        st = self._states[elevator.id]
        if not st.queue or st.queue[-1] != request.src:
            st.queue.append(request.src)
        if st.queue[-1] != request.dst:
            st.queue.append(request.dst)
        self._pending_counts[elevator.id] = self._pending_counts.get(elevator.id, 0) + 1

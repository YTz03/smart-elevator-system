"""Thread-safe bounded session manager for Allocator-as-a-Service."""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from smart_elevator.allocator import DEFAULT_ALGORITHM, list_algorithms
from smart_elevator.api.schemas import (
    SessionLimitError,
    SessionNotFoundError,
    SessionNotInitializedError,
    UnknownAlgorithmError,
)
from smart_elevator.contract import (
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    validate_elevator_state_for_building,
    validate_request_for_building,
    validate_response_for_request,
)


@dataclass
class AllocatorSession:
    """Isolated stateful allocator session."""

    session_id: str
    algorithm: str
    display_name: str
    allocator: Any
    created_at: float
    last_used_at: float
    config: SimulationConfig | None = None
    initialized: bool = False


class SessionManager:
    """Thread-safe in-memory store for isolated allocator sessions."""

    def __init__(
        self,
        *,
        plugins_dir: Path | None = None,
        max_sessions: int = 128,
        session_ttl_s: float = 1800.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._plugins_dir = plugins_dir
        self._max_sessions = max_sessions
        self._session_ttl_s = session_ttl_s
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, AllocatorSession] = {}

    def _evict_expired_locked(self, now: float) -> None:
        if self._session_ttl_s <= 0:
            return
        expired_ids = [
            sid
            for sid, sess in self._sessions.items()
            if (now - sess.last_used_at) > self._session_ttl_s
        ]
        for sid in expired_ids:
            del self._sessions[sid]

    def _get_locked(self, session_id: str, now: float) -> AllocatorSession:
        self._evict_expired_locked(now)
        sess = self._sessions.get(session_id)
        if sess is None:
            raise SessionNotFoundError(session_id)
        sess.last_used_at = now
        return sess

    def active_count(self) -> int:
        """Return number of active non-expired sessions."""
        with self._lock:
            self._evict_expired_locked(self._clock())
            return len(self._sessions)

    def create_session(self, algorithm: str = DEFAULT_ALGORITHM) -> AllocatorSession:
        """Create and store a new isolated allocator session."""
        norm = algorithm.strip().lower()
        entries = list_algorithms(plugins_dir=self._plugins_dir)
        by_key = {entry.key: entry for entry in entries}
        entry = by_key.get(norm)
        if entry is None:
            available = ", ".join(by_key.keys())
            raise UnknownAlgorithmError(
                f"Unknown algorithm '{algorithm}'. Available algorithms: {available}"
            )

        now = self._clock()
        with self._lock:
            self._evict_expired_locked(now)
            if len(self._sessions) >= self._max_sessions:
                raise SessionLimitError(self._max_sessions)

            session_id = uuid.uuid4().hex
            session = AllocatorSession(
                session_id=session_id,
                algorithm=entry.key,
                display_name=entry.display_name,
                allocator=entry.factory(),
                created_at=now,
                last_used_at=now,
            )
            self._sessions[session_id] = session
            return session

    def get_session(self, session_id: str) -> AllocatorSession:
        """Look up an active session by ID."""
        with self._lock:
            return self._get_locked(session_id, self._clock())

    def init_session(self, session_id: str, config: SimulationConfig) -> AllocatorSession:
        """Initialize a session's allocator with a validated SimulationConfig."""
        with self._lock:
            sess = self._get_locked(session_id, self._clock())
            sess.allocator.init(config)
            sess.config = config
            sess.initialized = True
            return sess

    def update_state(self, session_id: str, state: ElevatorState) -> AllocatorSession:
        """Validate `state` against the session building and forward to the allocator."""
        with self._lock:
            sess = self._get_locked(session_id, self._clock())
            if not sess.initialized or sess.config is None:
                raise SessionNotInitializedError(session_id)
            validate_elevator_state_for_building(state, sess.config.building)
            sess.allocator.update_state(state)
            return sess

    def allocate(self, session_id: str, request: Request) -> Response:
        """Validate `request` & outgoing `Response` (Rule 8) on an initialized session."""
        with self._lock:
            sess = self._get_locked(session_id, self._clock())
            if not sess.initialized or sess.config is None:
                raise SessionNotInitializedError(session_id)
            validate_request_for_building(request, sess.config.building)
            response = sess.allocator.allocate(request)
            validate_response_for_request(response, request, sess.config.building)
            return response

    def delete_session(self, session_id: str) -> None:
        """Close and remove an active session."""
        with self._lock:
            self._evict_expired_locked(self._clock())
            if session_id not in self._sessions:
                raise SessionNotFoundError(session_id)
            del self._sessions[session_id]

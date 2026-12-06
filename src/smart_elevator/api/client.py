"""Remote HTTP client adapter implementing `AllocatorProtocol` over `httpx`."""

from __future__ import annotations

import math
from types import TracebackType
from typing import Any, Self

import httpx

from smart_elevator.allocator import DEFAULT_ALGORITHM
from smart_elevator.api.schemas import RemoteAllocatorError
from smart_elevator.contract import (
    ContractValidationError,
    ElevatorState,
    Request,
    Response,
    SimulationConfig,
    parse_response,
)


class RemoteAllocatorClient:
    """Bridges an external HTTP Allocator-as-a-Service into `BuildingSimulator`."""

    def __init__(
        self,
        base_url: str,
        *,
        algorithm: str = DEFAULT_ALGORITHM,
        timeout_s: float = 10.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        cleaned_url = base_url.strip().rstrip("/")
        if not cleaned_url.startswith(("http://", "https://")) or len(cleaned_url) <= 8:
            raise ContractValidationError(
                f"RemoteAllocatorClient.base_url must start with http:// or https://, got {base_url!r}"
            )
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise ContractValidationError(
                f"RemoteAllocatorClient.timeout_s must be a finite number > 0, got {timeout_s!r}"
            )
        self.base_url = cleaned_url
        self.algorithm = algorithm
        self.timeout_s = float(timeout_s)
        self.session_id: str | None = None
        self._owns_client = http_client is None
        self.http_client = (
            http_client
            if http_client is not None
            else httpx.Client(base_url=self.base_url, timeout=self.timeout_s)
        )

    def _url(self, path: str) -> str:
        if self._owns_client:
            return path
        return f"{self.base_url}{path}"

    def _post_json(self, path: str, payload: dict[str, Any]) -> Any:
        try:
            resp = self.http_client.post(
                self._url(path),
                json=payload,
                timeout=self.timeout_s,
            )
        except httpx.TimeoutException as exc:
            raise RemoteAllocatorError(
                f"Remote allocator timed out calling {path}: {exc}",
                status_code=504,
            ) from exc
        except httpx.HTTPError as exc:
            raise RemoteAllocatorError(
                f"Remote allocator transport error calling {path}: {exc}",
                status_code=502,
            ) from exc

        if resp.status_code >= 400:
            detail_msg = resp.text
            try:
                err_json = resp.json()
                if isinstance(err_json, dict) and isinstance(err_json.get("error"), dict):
                    detail_msg = str(err_json["error"].get("message", detail_msg))
            except ValueError:
                pass
            raise RemoteAllocatorError(
                f"Remote allocator returned HTTP {resp.status_code} on {path}: {detail_msg}",
                status_code=502,
            )

        try:
            return resp.json()
        except ValueError as exc:
            raise RemoteAllocatorError(
                f"Remote allocator returned non-JSON body on {path}",
                status_code=502,
            ) from exc

    def _close_remote_session(self) -> None:
        if self.session_id is None:
            return
        sid = self.session_id
        self.session_id = None
        try:
            self.http_client.delete(
                self._url(f"/api/allocator/sessions/{sid}"),
                timeout=self.timeout_s,
            )
        except httpx.HTTPError:
            pass

    def init(self, config: SimulationConfig) -> None:
        """Create a remote session and initialize it with `SimulationConfig`."""
        self._close_remote_session()
        created = self._post_json(
            "/api/allocator/sessions",
            {"algorithm": self.algorithm},
        )
        if not isinstance(created, dict) or not isinstance(created.get("session_id"), str):
            raise RemoteAllocatorError(
                "Remote allocator session creation response missing 'session_id'"
            )
        self.session_id = created["session_id"]
        self._post_json(
            f"/api/allocator/sessions/{self.session_id}/init",
            config.model_dump(mode="json", exclude_none=True),
        )

    def update_state(self, state: ElevatorState) -> None:
        """Send live `ElevatorState` (omitting `None` sensor fields) to the remote session."""
        if self.session_id is None:
            raise RemoteAllocatorError(
                "RemoteAllocatorClient must be initialized via init() before update_state()"
            )
        self._post_json(
            f"/api/allocator/sessions/{self.session_id}/update_state",
            state.model_dump(mode="json", exclude_none=True),
        )

    def allocate(self, request: Request) -> Response:
        """Request an elevator assignment and validate the returned `Response`."""
        if self.session_id is None:
            raise RemoteAllocatorError(
                "RemoteAllocatorClient must be initialized via init() before allocate()"
            )
        raw = self._post_json(
            f"/api/allocator/sessions/{self.session_id}/allocate",
            request.model_dump(mode="json", exclude_none=True),
        )
        try:
            return parse_response(raw)
        except ContractValidationError as exc:
            raise RemoteAllocatorError(
                f"Remote allocator returned invalid contract Response: {exc}"
            ) from exc

    def close(self) -> None:
        """Close the remote session and release HTTP client resources if owned."""
        self._close_remote_session()
        if self._owns_client:
            self.http_client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

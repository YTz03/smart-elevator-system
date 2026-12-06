"""Strict Pydantic v2 DTOs and API exception hierarchy for `smart_elevator.api`."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from smart_elevator.allocator import DEFAULT_ALGORITHM
from smart_elevator.contract import (
    AllocationError,
    OutputCsvRow,
    Request,
    SimulationMetrics,
    SmartElevatorError,
)
from smart_elevator.generator import ArrivalMode, GeneratorOptions
from smart_elevator.simulator import SimulatorOptions


class ApiError(SmartElevatorError):
    """Base structured HTTP API error."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class UnknownAlgorithmError(ApiError):
    """Raised when an algorithm key is not registered or discovered."""

    def __init__(self, message: str) -> None:
        super().__init__("UNKNOWN_ALGORITHM", message, status_code=404)


class SessionNotFoundError(ApiError):
    """Raised when a session_id does not exist, expired, or was deleted."""

    def __init__(self, session_id: str) -> None:
        super().__init__(
            "SESSION_NOT_FOUND",
            f"Allocator session '{session_id}' was not found or has expired",
            status_code=404,
        )


class SessionNotInitializedError(ApiError):
    """Raised when update_state or allocate is called before init."""

    def __init__(self, session_id: str) -> None:
        super().__init__(
            "SESSION_NOT_INITIALIZED",
            f"Allocator session '{session_id}' must be initialized via /init first",
            status_code=409,
        )


class SessionLimitError(ApiError):
    """Raised when active session count reaches max_sessions."""

    def __init__(self, max_sessions: int) -> None:
        super().__init__(
            "SESSION_LIMIT_REACHED",
            f"Maximum active session limit ({max_sessions}) reached",
            status_code=429,
        )


class RemoteAllocatorError(AllocationError):
    """Raised when communicating with a remote allocator service fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 502,
        details: list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = "REMOTE_ALLOCATOR_ERROR"
        self.message = message
        self.status_code = status_code
        self.details = details


class _StrictApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ServiceErrorDetail(_StrictApiModel):
    code: str
    message: str
    details: list[Any] | None = None


class ServiceErrorEnvelope(_StrictApiModel):
    error: ServiceErrorDetail


class HealthResponse(_StrictApiModel):
    status: Literal["ok"]
    service: str
    default_algorithm: str
    active_sessions: int


class AlgorithmInfo(_StrictApiModel):
    key: str
    display_name: str
    is_default: bool


class AlgorithmsResponse(_StrictApiModel):
    default_algorithm: str
    algorithms: list[AlgorithmInfo]


class PresetInfo(_StrictApiModel):
    id: str
    name: str
    config: dict[str, Any]


class PresetsResponse(_StrictApiModel):
    presets: list[PresetInfo]


class SessionCreatePayload(_StrictApiModel):
    algorithm: str = DEFAULT_ALGORITHM


class SessionInfoResponse(_StrictApiModel):
    session_id: str
    algorithm: str
    display_name: str
    initialized: bool


class SessionInitResponse(_StrictApiModel):
    session_id: str
    algorithm: str
    initialized: bool
    building_name: str
    elevator_count: int


class SessionStateAckResponse(_StrictApiModel):
    status: Literal["ok"]
    session_id: str
    elevator_id: str
    time_s: float


class SessionDeleteResponse(_StrictApiModel):
    status: Literal["closed"]
    session_id: str


class ValidateConfigResponse(_StrictApiModel):
    valid: Literal[True]
    building_name: str
    seed: int
    elevator_count: int
    floors: list[int]


class GeneratorOptionsPayload(_StrictApiModel):
    num_requests: int | None = None
    duration_s: float = 20.0
    arrival_mode: ArrivalMode = "uniform"
    default_cap: int = 100
    default_fallback_count: int = 50
    lobby_ratio: float = 0.5
    lobby_depart_ratio: float = 0.6

    def to_options(self) -> GeneratorOptions:
        return GeneratorOptions(
            num_requests=self.num_requests,
            duration_s=self.duration_s,
            arrival_mode=self.arrival_mode,
            default_cap=self.default_cap,
            default_fallback_count=self.default_fallback_count,
            lobby_ratio=self.lobby_ratio,
            lobby_depart_ratio=self.lobby_depart_ratio,
        )


class SimulatorOptionsPayload(_StrictApiModel):
    avg_person_weight_kg: float = 75.0
    weight_spread_ratio: float = 0.5
    max_re_requests_per_passenger: int = 20

    def to_options(self) -> SimulatorOptions:
        return SimulatorOptions(
            avg_person_weight_kg=self.avg_person_weight_kg,
            weight_spread_ratio=self.weight_spread_ratio,
            max_re_requests_per_passenger=self.max_re_requests_per_passenger,
        )


class RemoteAllocatorTarget(_StrictApiModel):
    name: str
    base_url: str
    algorithm: str = DEFAULT_ALGORITHM
    timeout_s: float = 10.0

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("RemoteAllocatorTarget.name cannot be empty")
        return cleaned

    @field_validator("base_url")
    @classmethod
    def _validate_base_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")) or len(cleaned) <= 8:
            raise ValueError("RemoteAllocatorTarget.base_url must start with http:// or https://")
        return cleaned

    @field_validator("timeout_s")
    @classmethod
    def _validate_timeout(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
            raise ValueError("RemoteAllocatorTarget.timeout_s must be a finite number > 0")
        return float(value)


class GenerateRequestsPayload(_StrictApiModel):
    config: dict[str, Any]
    generator_options: GeneratorOptionsPayload | None = None


class GenerateRequestsResponse(_StrictApiModel):
    count: int
    requests: list[Request]
    requests_csv: str


class SimulatePayload(_StrictApiModel):
    config: dict[str, Any]
    algorithms: list[str] | None = None
    remote_allocators: list[RemoteAllocatorTarget] = Field(default_factory=list)
    requests: list[dict[str, Any]] | None = None
    requests_csv: str | None = None
    generator_options: GeneratorOptionsPayload | None = None
    simulator_options: SimulatorOptionsPayload | None = None


class SimulationTargetResult(_StrictApiModel):
    key: str
    display_name: str
    source: Literal["local", "remote"]
    metrics: SimulationMetrics
    re_request_count: int
    events: list[OutputCsvRow]
    output_csv: str


class SimulateResponse(_StrictApiModel):
    building_name: str
    seed: int
    request_count: int
    requests_csv: str
    results: list[SimulationTargetResult]


class ReplayPayload(_StrictApiModel):
    config: dict[str, Any]
    output_csv: str


class ReplayResponse(_StrictApiModel):
    building_name: str
    seed: int
    event_count: int
    metrics: SimulationMetrics
    events: list[OutputCsvRow]

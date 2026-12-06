"""Validated options for deterministic passenger request generation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from smart_elevator.contract import ContractValidationError

ArrivalMode = Literal["uniform", "poisson"]


def _is_valid_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


@dataclass(frozen=True)
class GeneratorOptions:
    """Configuration options (external to SimulationConfig) for request generation."""

    num_requests: int | None = None
    duration_s: float = 20.0
    arrival_mode: ArrivalMode = "uniform"
    default_cap: int = 100
    default_fallback_count: int = 50
    lobby_ratio: float = 0.5
    lobby_depart_ratio: float = 0.6

    def __post_init__(self) -> None:
        if self.num_requests is not None and (
            not _is_valid_int(self.num_requests) or self.num_requests < 0
        ):
            raise ContractValidationError(
                f"GeneratorOptions.num_requests must be an integer >= 0, got {self.num_requests!r}"
            )

        if not _is_finite_number(self.duration_s) or self.duration_s <= 0:
            raise ContractValidationError(
                f"GeneratorOptions.duration_s must be a finite number > 0, got {self.duration_s!r}"
            )

        if self.arrival_mode not in ("uniform", "poisson"):
            raise ContractValidationError(
                f"GeneratorOptions.arrival_mode must be 'uniform' or 'poisson', got {self.arrival_mode!r}"
            )

        if not _is_valid_int(self.default_cap) or self.default_cap < 0:
            raise ContractValidationError(
                f"GeneratorOptions.default_cap must be an integer >= 0, got {self.default_cap!r}"
            )

        if not _is_valid_int(self.default_fallback_count) or self.default_fallback_count < 0:
            raise ContractValidationError(
                "GeneratorOptions.default_fallback_count must be an integer >= 0, "
                f"got {self.default_fallback_count!r}"
            )

        for field_name, ratio in (
            ("lobby_ratio", self.lobby_ratio),
            ("lobby_depart_ratio", self.lobby_depart_ratio),
        ):
            if not _is_finite_number(ratio) or not (0.0 <= ratio <= 1.0):
                raise ContractValidationError(
                    f"GeneratorOptions.{field_name} must be in [0.0, 1.0], got {ratio!r}"
                )

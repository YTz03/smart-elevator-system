"""Validated external options for the building physics simulator."""

from __future__ import annotations

import math
from dataclasses import dataclass

from smart_elevator.contract import ContractValidationError


def _is_valid_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


@dataclass(frozen=True)
class SimulatorOptions:
    """External simulator parameters outside SimulationConfig."""

    avg_person_weight_kg: float = 75.0
    weight_spread_ratio: float = 0.5
    max_re_requests_per_passenger: int = 20

    def __post_init__(self) -> None:
        if not _is_finite_number(self.avg_person_weight_kg) or self.avg_person_weight_kg <= 0:
            raise ContractValidationError(
                "SimulatorOptions.avg_person_weight_kg must be a finite number > 0, "
                f"got {self.avg_person_weight_kg!r}"
            )
        if not _is_finite_number(self.weight_spread_ratio) or not (
            0.0 <= self.weight_spread_ratio < 1.0
        ):
            raise ContractValidationError(
                "SimulatorOptions.weight_spread_ratio must be in [0.0, 1.0), "
                f"got {self.weight_spread_ratio!r}"
            )
        if (
            not _is_valid_int(self.max_re_requests_per_passenger)
            or self.max_re_requests_per_passenger < 0
        ):
            raise ContractValidationError(
                "SimulatorOptions.max_re_requests_per_passenger must be an integer >= 0, "
                f"got {self.max_re_requests_per_passenger!r}"
            )

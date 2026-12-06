"""Strict Pydantic v2 models implementing the shared class contract (CONTRACT.md)."""

from __future__ import annotations

import math
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)


def _ensure_finite(value: float) -> float | int:
    """Reject NaN and Inf values on numeric contract fields."""
    if not math.isfinite(value):
        raise ValueError("Numeric value must be finite")
    return value


StrictNumber = Annotated[StrictFloat | StrictInt, AfterValidator(_ensure_finite)]


class _StrictModel(BaseModel):
    """Base model forbidding unknown keys per CONTRACT.md Section 2."""

    model_config = ConfigDict(extra="forbid")


class FloorRange(_StrictModel):
    """Inclusive range of integer floors: {"min": int, "max": int}."""

    min: StrictInt
    max: StrictInt

    @model_validator(mode="after")
    def _validate_bounds(self) -> FloorRange:
        # Rule 4: max >= min
        if self.max < self.min:
            raise ValueError(f"FloorRange max ({self.max}) must be >= min ({self.min})")
        return self

    def to_set(self) -> frozenset[int]:
        """Expand the inclusive range into a frozenset of floor integers."""
        return frozenset(range(self.min, self.max + 1))


Floors = FloorRange | list[StrictInt]


def expand_floors(floors: Floors) -> frozenset[int]:
    """Expand a Floors definition into a frozenset of unique integer floors."""
    if isinstance(floors, FloorRange):
        return floors.to_set()
    if len(floors) == 0:
        raise ValueError("Floor list must contain at least one floor")
    if len(set(floors)) != len(floors):
        raise ValueError("Floor list must not contain duplicates")
    return frozenset(floors)


class BoardingTime(_StrictModel):
    """Normal-distribution parameters for single-passenger boarding/alighting time."""

    mean: StrictNumber = Field(gt=0)
    std: StrictNumber = Field(ge=0)
    min: StrictNumber = Field(ge=0)

    @model_validator(mode="after")
    def _validate_min_le_mean(self) -> BoardingTime:
        # Rule 5: min <= mean
        if self.min > self.mean:
            raise ValueError(f"boarding_time_s.min ({self.min}) must be <= mean ({self.mean})")
        return self


class Elevator(_StrictModel):
    """Static physical and operational specification of a single elevator."""

    id: StrictStr = Field(min_length=1)
    floors: Floors
    initial_floor: StrictInt
    max_weight_kg: StrictNumber = Field(gt=0)
    max_persons: StrictInt = Field(ge=1)
    door_open_s: StrictNumber = Field(ge=0)
    door_close_s: StrictNumber = Field(ge=0)
    max_speed_floors_per_s: StrictNumber = Field(gt=0)
    acceleration_floors_per_s2: StrictNumber = Field(gt=0)
    boarding_time_s: BoardingTime

    @model_validator(mode="after")
    def _validate_floors_and_initial(self) -> Elevator:
        served = expand_floors(self.floors)
        # Rule 3: initial_floor must be in this elevator's served floors
        if self.initial_floor not in served:
            raise ValueError(
                f"Elevator '{self.id}' initial_floor ({self.initial_floor}) "
                "is not in its served floors"
            )
        return self

    def served_floors(self) -> frozenset[int]:
        """Return the set of floors served by this elevator."""
        return expand_floors(self.floors)

    def serves(self, src: int, dst: int) -> bool:
        """Return True if this elevator serves both `src` and `dst`."""
        served = self.served_floors()
        return src in served and dst in served


BuildingType = Literal["office", "residential", "hotel", "hospital", "mixed"]


class BuildingMetadata(_StrictModel):
    """Optional structured hints about the building."""

    building_type: BuildingType | None = None
    lobby_floor: StrictInt | None = None
    occupants: StrictInt | None = Field(default=None, ge=0)
    timezone: StrictStr | None = None
    notes: StrictStr | None = None


class Building(_StrictModel):
    """Building definition including floors, optional metadata, and elevators."""

    name: StrictStr = Field(min_length=1)
    address: StrictStr | None = None
    floors: Floors
    metadata: BuildingMetadata | None = None
    elevators: list[Elevator] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_building_rules(self) -> Building:
        building_floors = expand_floors(self.floors)

        seen_ids: set[str] = set()
        for elev in self.elevators:
            # Rule 1: unique elevator IDs
            if elev.id in seen_ids:
                raise ValueError(f"Duplicate elevator id '{elev.id}'")
            seen_ids.add(elev.id)

            # Rule 2: elevator floors must be a subset of building floors
            elev_floors = elev.served_floors()
            if not elev_floors.issubset(building_floors):
                extra = sorted(elev_floors - building_floors)
                raise ValueError(
                    f"Elevator '{elev.id}' serves floors outside building: {extra}"
                )

        # Rule 7: lobby_floor must be one of the building floors
        if (
            self.metadata is not None
            and self.metadata.lobby_floor is not None
            and self.metadata.lobby_floor not in building_floors
        ):
            raise ValueError(
                f"metadata.lobby_floor ({self.metadata.lobby_floor}) "
                "is not in building floors"
            )

        return self

    def all_floors(self) -> frozenset[int]:
        """Return the set of all floors in this building."""
        return expand_floors(self.floors)

    def get_elevator(self, elevator_id: str) -> Elevator | None:
        """Return the elevator with `elevator_id`, or None if not found."""
        for elev in self.elevators:
            if elev.id == elevator_id:
                return elev
        return None

    def eligible_elevators(self, src: int, dst: int) -> list[Elevator]:
        """Return all elevators that serve both `src` and `dst`."""
        return [elev for elev in self.elevators if elev.serves(src, dst)]


class SimulationConfig(_StrictModel):
    """Root simulation configuration (CONTRACT.md Section 4)."""

    seed: StrictInt
    building: Building


class Request(_StrictModel):
    """Online destination-dispatch passenger request (CONTRACT.md Section 9)."""

    request_id: StrictStr = Field(min_length=1)
    time_s: StrictNumber = Field(ge=0)
    src: StrictInt
    dst: StrictInt

    @model_validator(mode="after")
    def _validate_src_ne_dst(self) -> Request:
        # Rule 6 (intrinsic): src != dst
        if self.src == self.dst:
            raise ValueError(
                f"Request '{self.request_id}' src ({self.src}) must differ from dst ({self.dst})"
            )
        return self


class Response(_StrictModel):
    """Allocator assignment response (CONTRACT.md Section 10)."""

    request_id: StrictStr
    elevator_id: StrictStr


class ElevatorState(_StrictModel):
    """Dynamic elevator telemetry report (CONTRACT.md Section 8)."""

    elevator_id: StrictStr
    time_s: StrictNumber = Field(ge=0)
    floor: StrictInt
    queue: list[StrictInt]
    persons: StrictInt | None = Field(default=None, ge=0)
    load_kg: StrictNumber | None = Field(default=None, ge=0)


OutputEvent = Literal["ASSIGN", "PICKUP", "DROPOFF"]


class OutputCsvRow(_StrictModel):
    """Single logged event row in output.csv (CONTRACT.md Section 12)."""

    request_id: StrictStr
    time_s: StrictNumber = Field(ge=0)
    src: StrictInt
    dst: StrictInt
    elevator_id: StrictStr
    event: OutputEvent
    floor: StrictInt

    @model_validator(mode="after")
    def _validate_event_floor(self) -> OutputCsvRow:
        if self.event in ("ASSIGN", "PICKUP") and self.floor != self.src:
            raise ValueError(
                f"OutputCsvRow '{self.request_id}' event '{self.event}' "
                f"must have floor == src ({self.src}), got {self.floor}"
            )
        if self.event == "DROPOFF" and self.floor != self.dst:
            raise ValueError(
                f"OutputCsvRow '{self.request_id}' event 'DROPOFF' "
                f"must have floor == dst ({self.dst}), got {self.floor}"
            )
        return self

# Data Model: Shared Contract & Validation (`001-contract`)

**Date**: 2026-12-06  
**Feature**: `001-contract`  
**Spec**: [`spec.md`](spec.md)

All contract models inherit from a strict base (`ConfigDict(extra="forbid")`), disallowing any unknown keys per `CONTRACT.md` Section 2. Integer fields use `StrictInt` (rejecting `bool` and strings), number fields use `StrictFloat | StrictInt` with finiteness enforced, and string fields use `StrictStr`.

---

## 1. Domain Exceptions (`exceptions.py`)

| Exception | Parent | Purpose |
| :--- | :--- | :--- |
| `SmartElevatorError` | `Exception` | Base exception for all `smart_elevator` domain errors |
| `ContractValidationError` | `SmartElevatorError` | Raised on JSON syntax, schema, CSV format, or Section 13 semantic rule violations |
| `AllocationError` | `SmartElevatorError` | Raised when allocation fails or violates protocol preconditions |

---

## 2. Core Contract Entities (`models.py`)

### `FloorRange` & `Floors`
- `FloorRange`:
  - `min: StrictInt` (required)
  - `max: StrictInt` (required)
  - **Rule 4**: `max >= min`
  - Method: `to_set() -> frozenset[int]`
- `Floors = FloorRange | list[StrictInt]`
  - List form requires `len >= 1` and no duplicate integers.
- Helper: `expand_floors(floors: Floors) -> frozenset[int]`

### `BoardingTime`
- `mean: StrictNumber` (`> 0`)
- `std: StrictNumber` (`>= 0`)
- `min: StrictNumber` (`>= 0`)
- **Rule 5**: `min <= mean`

### `Elevator`
- `id: StrictStr` (`min_length=1`)
- `floors: Floors`
- `initial_floor: StrictInt`
- `max_weight_kg: StrictNumber` (`> 0`)
- `max_persons: StrictInt` (`>= 1`)
- `door_open_s: StrictNumber` (`>= 0`)
- `door_close_s: StrictNumber` (`>= 0`)
- `max_speed_floors_per_s: StrictNumber` (`> 0`)
- `acceleration_floors_per_s2: StrictNumber` (`> 0`)
- `boarding_time_s: BoardingTime`
- **Rule 3**: `initial_floor in expand_floors(floors)`
- Helpers:
  - `served_floors() -> frozenset[int]`
  - `serves(src: int, dst: int) -> bool`

### `BuildingMetadata`
- `building_type: Literal["office", "residential", "hotel", "hospital", "mixed"] | None = None`
- `lobby_floor: StrictInt | None = None`
- `occupants: StrictInt | None = None` (`>= 0` when set)
- `timezone: StrictStr | None = None`
- `notes: StrictStr | None = None`

### `Building`
- `name: StrictStr` (`min_length=1`)
- `address: StrictStr | None = None`
- `floors: Floors`
- `metadata: BuildingMetadata | None = None`
- `elevators: list[Elevator]` (`min_length=1`)
- **Rule 1**: All `elevator.id` values are unique.
- **Rule 2**: Each elevator's `served_floors()` is a subset of `expand_floors(building.floors)`.
- **Rule 7**: If `metadata` and `metadata.lobby_floor` are present, `lobby_floor in expand_floors(building.floors)`.
- Helpers:
  - `all_floors() -> frozenset[int]`
  - `get_elevator(elevator_id: str) -> Elevator | None`
  - `eligible_elevators(src: int, dst: int) -> list[Elevator]`

### `SimulationConfig`
- `seed: StrictInt` (required)
- `building: Building` (required)

---

## 3. Runtime & CSV Entities (`models.py`)

### `Request` (also `RequestsCsvRow`)
- `request_id: StrictStr` (`min_length=1`)
- `time_s: StrictNumber` (`>= 0`)
- `src: StrictInt`
- `dst: StrictInt`
- **Rule 6 (intrinsic)**: `src != dst`
- **Rule 6 (building-contextual)**: `len(building.eligible_elevators(src, dst)) >= 1`

### `Response`
- `request_id: StrictStr` (required)
- `elevator_id: StrictStr` (required)
- **Rule 8 (request + building contextual)**:
  - `response.request_id == request.request_id`
  - `building.get_elevator(response.elevator_id)` exists
  - `elevator.serves(request.src, request.dst)` is `True`

### `ElevatorState`
- `elevator_id: StrictStr` (required)
- `time_s: StrictNumber` (`>= 0`)
- `floor: StrictInt` (required)
- `queue: list[StrictInt]` (required, may be empty `[]`)
- `persons: StrictInt | None = None` (`>= 0` when set)
- `load_kg: StrictNumber | None = None` (`>= 0` when set)
- **Building-contextual rules**:
  - `elevator_id` exists in `building`
  - `floor in building.all_floors()` (allows express cars in transit to report intermediate passed floors)
  - Every `stop` in `queue` is in `elevator.served_floors()`

### `OutputEvent` & `OutputCsvRow`
- `OutputEvent = Literal["ASSIGN", "PICKUP", "DROPOFF"]`
- `OutputCsvRow`:
  - `request_id: StrictStr`
  - `time_s: StrictNumber` (`>= 0`)
  - `src: StrictInt`
  - `dst: StrictInt`
  - `elevator_id: StrictStr`
  - `event: OutputEvent`
  - `floor: StrictInt`
- **Event-floor consistency**:
  - If `event in ("ASSIGN", "PICKUP")`: `floor == src`
  - If `event == "DROPOFF"`: `floor == dst`

---

## 4. Metrics Entities (`metrics.py`)

### `RequestMetrics`
- `request_id: str`
- `elevator_id: str`
- `assign_time_s: float`
- `pickup_time_s: float`
- `dropoff_time_s: float`
- `wait_time_s: float` (`pickup_time_s - assign_time_s`)
- `ride_time_s: float` (`dropoff_time_s - pickup_time_s`)
- `total_time_s: float` (`dropoff_time_s - assign_time_s`)

### `MetricStats`
- `avg: float`
- `max: float`

### `SimulationMetrics`
- `completed_count: int`
- `unboarded_count: int` (count of `ASSIGN`-only `request_id`s)
- `wait_time_s: MetricStats` (`0.0 / 0.0` when `completed_count == 0`)
- `ride_time_s: MetricStats`
- `total_time_s: MetricStats`
- `per_request: list[RequestMetrics]`

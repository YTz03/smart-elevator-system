# Feature Specification: Deterministic Request Auto-Generator

**Feature Branch**: `002-generator`

**Created**: 2026-12-06

**Status**: Implemented

**Input**: User description: "Deterministic time-based destination-dispatch request auto-generator taking SimulationConfig as input and producing contract-compliant requests.csv"

## Clarifications

### Session 2026-12-06

- Q: Which passenger traffic pattern should `002-generator` support? → A: Single simple mode: 50% lobby traffic (60% lobby-to-floor, 40% floor-to-lobby when `lobby_floor` is configured and served) and 50% uniform random inter-floor traffic.
- Q: How should request count and arrival times be controlled? → A: Configurable `num_requests` and `duration_s`, falling back to `min(100, occupants)` (or `50` when `occupants` is omitted) with flat uniform random arrival times between `0.5` and `duration_s` by default, plus an optional Poisson arrival mode.
- Q: Should `002-generator` include a standalone CLI in addition to the library API? → A: Yes, provide both the library API and a runnable CLI command to generate `requests.csv` directly from any `config.json`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generate Deterministic, Contract-Valid Passenger Requests (Priority: P1)

Given a valid building and simulation configuration, the generator produces a reproducible stream of destination-dispatch passenger requests driven exclusively by the configuration's random seed. Every generated request has distinct origin and destination floors (`src != dst`) and is guaranteed to be servable by at least one single elevator in the building (even in zoned/express buildings), using 50% lobby-centric trips (when a lobby floor is defined) and 50% inter-floor trips.

**Why this priority**: The simulator and all allocation benchmarks require a reproducible, contract-compliant passenger workload so different allocation algorithms can be compared fairly on the exact same requests.

**Independent Test**: Can be fully tested by generating requests from the reference `Ariel Tower` configuration (and zoned/express variants) with identical and distinct seeds, verifying byte-for-byte identical output for identical seeds, `src != dst`, and 100% reachability (Rule 6).

**Acceptance Scenarios**:

1. **Given** a valid simulation configuration with `seed = 42`, **When** requests are generated twice with the same options, **Then** both runs produce the exact same sequence of `(request_id, time_s, src, dst)` entries; changing `seed` produces a different stream.
2. **Given** a zoned building with express elevators (such as `Ariel Tower` where `E2` skips floors `1..9`) and basement floors, **When** requests are generated, **Then** every request is servable by at least one single elevator (Rule 6) and has `src != dst`.
3. **Given** a building with `metadata.lobby_floor` set and served by elevators, **When** a large batch of requests is generated, **Then** approximately half involve the lobby floor (~60% departing lobby, ~40% arriving at lobby) and the remaining half are uniform inter-floor trips.

---

### User Story 2 - Configure Workload Size & Arrival Timing (Priority: P1)

A user or benchmark script controls how many requests are generated and over what time window (`duration_s`), with a smart fallback when no explicit count is given (`min(100, metadata.occupants)`, or `50` if `occupants` is omitted) and selectable arrival timing (`uniform` across `[0.5, duration_s]` by default, or `poisson` for realistic bursty arrivals).

**Why this priority**: Different experiments need anything from small 10-request smoke tests to heavy rush-hour bursts without modifying the strict `config.json` contract.

**Independent Test**: Can be tested by varying `num_requests`, `metadata.occupants`, `duration_s`, and `arrival_mode` (`uniform` vs `poisson`) and verifying exact counts, timestamp bounds, determinism, and valid error rejection on invalid options.

**Acceptance Scenarios**:

1. **Given** a configuration with `metadata.occupants = 900` and no explicit `num_requests`, **When** generated with defaults, **Then** `100` requests are produced (`min(100, 900)`); when `occupants = 12`, `12` requests are produced; when `occupants` is omitted, `50` requests are produced.
2. **Given** an explicit `num_requests` (such as `15` or `250`) and `duration_s = 60`, **When** generated in `uniform` mode, **Then** exactly `num_requests` requests are produced with timestamps within `[0.5, 60.0]`.
3. **Given** `arrival_mode = poisson`, **When** generated with `num_requests` and `duration_s`, **Then** exactly `num_requests` deterministic requests are produced within `[0.5, duration_s]` with realistic clustered inter-arrival intervals.

---

### User Story 3 - Export `requests.csv` via Library or CLI (Priority: P2)

A user or automated script generates a ready-to-use `requests.csv` file directly from a `config.json` file either programmatically or from a standalone command-line invocation, formatted strictly per `CONTRACT.md` Section 11.

**Why this priority**: Standalone `requests.csv` generation allows classmates' simulators, grading harnesses, and reproducible benchmark runs to consume generated workloads directly.

**Independent Test**: Can be tested by running the generator to write `requests.csv` (via both the library function and CLI) and reading the file back through the contract CSV reader to verify header, sorting, and Rule 6 compliance.

**Acceptance Scenarios**:

1. **Given** a valid `config.json` and an output destination, **When** the generator exports `requests.csv` via library call or CLI, **Then** a UTF-8 CSV file with header `request_id,time_s,src,dst` sorted ascending by `(time_s, request_id)` is created and passes contract validation.
2. **Given** an invalid configuration file path, invalid contract JSON, or invalid generator options (`duration_s <= 0`, `num_requests < 0`), **When** invoked via library or CLI, **Then** execution fails fast with a clear error message and non-zero CLI exit code.

---

### Edge Cases

- **Zero requests requested**: When `num_requests == 0` or `metadata.occupants == 0` (with `num_requests` omitted), the generator returns an empty list and writes a valid header-only `requests.csv`.
- **Single-floor building with positive request count**: If no elevator in the building serves at least two distinct floors and the resolved request count is `> 0`, generation fails immediately with a descriptive error rather than looping or producing invalid `src == dst` requests.
- **Short simulation window (`duration_s < 0.5`)**: When `duration_s` is positive but less than `0.5` seconds (e.g., `0.2`), the arrival window starts at `0.0` (`[0.0, duration_s]`) instead of inverting `[0.5, duration_s]`.
- **Non-positive or non-finite options**: `duration_s <= 0`, `num_requests < 0`, `NaN`/`Inf` durations, or unknown arrival modes must be rejected immediately.
- **Building without `metadata` or `lobby_floor`**: When `lobby_floor` is absent (or not served by the selected elevator), all trips for that elevator use uniform random `(src, dst)` pairs; when `occupants` is absent and `num_requests` is omitted, the count defaults to `50`.
- **Equal rounded timestamps**: When two requests round to the same `time_s`, they receive unique `request_id` values (`R1`, `R2`, ...) and remain sorted ascending by `(time_s, request_id)`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The generator MUST accept any validated `SimulationConfig` without requiring extra non-contract keys inside `config.json`.
- **FR-002**: All stochastic decisions (counts/timestamps, elevator selection, floor sampling) MUST be driven deterministically from `SimulationConfig.seed` so identical inputs produce identical request lists and CSV files.
- **FR-003**: Every generated `Request` MUST satisfy `CONTRACT.md` Rule 6 (`src != dst` and at least one elevator in `building` serves both `src` and `dst`), including for zoned/express elevators and basement floors.
- **FR-004**: When `num_requests` is omitted, the generator MUST resolve the count as `min(100, metadata.occupants)` when `metadata.occupants` is present, or `50` when omitted; when `num_requests` is explicitly provided (`>= 0`), it MUST override the fallback.
- **FR-005**: The generator MUST support `duration_s > 0` (default `20.0`) and `arrival_mode` in `{uniform, poisson}` (default `uniform`), generating timestamps within `[0.5, duration_s]` (or `[0.0, duration_s]` when `duration_s < 0.5`) rounded consistently to 2 decimal places.
- **FR-006**: The generator MUST implement the 50% lobby / 50% inter-floor traffic distribution when `building.metadata.lobby_floor` is set and served by the chosen elevator (~60% `lobby -> other`, ~40% `other -> lobby`), and uniform random inter-floor pairs otherwise.
- **FR-007**: Generated requests MUST have unique `request_id` values (`R1`, `R2`, ...) and MUST be returned sorted ascending by `(time_s, request_id)`.
- **FR-008**: The generator MUST export `requests.csv` strictly conforming to `CONTRACT.md` Section 11 via the shared contract CSV writer.
- **FR-009**: The generator MUST provide a standalone CLI entry point accepting config path, output path, and optional workload options (`num_requests`, `duration_s`, `arrival_mode`), returning exit code `0` on success and non-zero with a clear error message on failure.
- **FR-010**: Invalid options (`num_requests < 0`, `duration_s <= 0`, non-finite numbers, invalid arrival mode) or buildings incapable of serving any trip when `count > 0` MUST fail fast with an explicit domain error.
- **FR-011**: The generator component MUST have zero dependencies on HTTP servers, web frameworks, simulator internals, allocator algorithms, or GUI toolkits.

### Key Entities

- **GeneratorOptions**: Workload parameters external to `SimulationConfig` (`num_requests`, `duration_s`, `arrival_mode`, `default_cap`, `default_fallback_count`, `lobby_ratio`, `lobby_depart_ratio`).
- **Request**: Contract-compliant passenger call (`request_id`, `time_s`, `src`, `dst`) defined by `001-contract`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of generated requests across any valid building (including `Ariel Tower` and disjoint zoned buildings) pass `001-contract` Rule 6 validation.
- **SC-002**: Running the generator twice with the same `SimulationConfig` and `GeneratorOptions` produces 100% identical `Request` sequences and identical `requests.csv` bytes.
- **SC-003**: Default count fallback produces `min(100, occupants)` when `occupants` is set and `50` when omitted, and explicit `num_requests` produces the exact requested count (including `0`).
- **SC-004**: Generated `requests.csv` files (from both library and CLI) round-trip cleanly through the `001-contract` CSV reader with zero validation errors.
- **SC-005**: All automated unit and CLI tests for the generator pass cleanly inside the isolated Docker environment before beginning Component #3 (`simulator`).

## Assumptions

- `config.json` remains strictly contract-compliant (`additionalProperties: false`); generator parameters are passed separately via `GeneratorOptions` or CLI flags.
- Elevator capacity (`max_persons`, `max_weight_kg`) and physics are handled by `003-simulator`, not by the request generator.

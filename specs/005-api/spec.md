# Feature Specification: Open Allocator Service & Simulation Gateway

**Feature Branch**: `005-api`

**Created**: 2026-12-06

**Status**: Implemented

**Input**: User description: "Thin decoupled gateway exposing Allocator-as-a-Service (init, update_state, allocate) over the shared CONTRACT.md interface, a pluggable remote allocator client adapter for the simulator, and simulation/generation/replay endpoints for dashboards and external clients"

## Clarifications

### Session 2026-12-06

- Q: How should external simulators or edge devices call the Allocator-as-a-Service endpoints? → A: Session-based endpoints only (create a session ID, then call init/update_state/allocate on it, and close/delete when finished) — safe for concurrent clients and parallel runs.
- Q: How should the simulation gateway return results and CSV exports for dashboards and scripts? → A: Inline JSON containing metrics, event rows, and ready-to-download requests.csv and output.csv text in one stateless response.
- Q: Should the simulation gateway also let callers benchmark an external remote allocator URL alongside local algorithms? → A: Yes — support both local algorithms (built-ins + algorithms/ drop-ins) and optional remote allocator URLs so callers and the GUI can benchmark a classmate's live allocator server side-by-side against smart_dd.
- Q: Which built-in building presets should the gateway expose out of the box? → A: Ariel Tower (data/example.config.json) only; users upload or paste custom JSON for other buildings.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open Remote Allocator Service ("Allocator-as-a-Service") (Priority: P1)

An external simulator (such as a classmate's simulator or a future hardware edge controller) connects to our service over the network, creates an isolated allocator session using any registered or discovered algorithm (defaulting to `smart_dd`), initializes it with a `SimulationConfig`, streams live `ElevatorState` updates (optionally omitting `persons` or `load_kg`), submits online `Request` calls to receive immediate Rule-8-compliant `Response` decisions, and closes the session when finished.

**Why this priority**: Keeping the allocation engine open and callable by any external simulator or edge device is a core architectural requirement of the project.

**Independent Test**: Can be fully tested by driving a session lifecycle end-to-end (create session → `init` → `update_state` → `allocate` → close session) with valid and invalid contract payloads and verifying Rule 8 compliance, session isolation, and clear client errors.

**Acceptance Scenarios**:

1. **Given** a running service, **When** a caller creates an allocator session without specifying an algorithm (or specifying `fcfs`, `scan`, or `smart_dd`), **Then** the service returns a unique session identifier bound to `smart_dd` (or the requested algorithm).
2. **Given** an active session initialized with a valid `SimulationConfig`, **When** the caller sends `ElevatorState` updates (including with `persons` or `load_kg` omitted) followed by a `Request`, **Then** the service returns a valid `Response` whose `elevator_id` serves both `src` and `dst` (Rule 8).
3. **Given** two concurrent sessions running different algorithms or buildings, **When** requests and state updates are sent to both, **Then** each session maintains completely isolated state without cross-talk.

---

### User Story 2 - Pluggable Remote Allocator Client Adapter (Priority: P1)

Our discrete-event simulator (`003-simulator`) uses a pluggable remote allocator client that speaks the exact same `init`, `update_state`, and `allocate` contract boundary as in-process allocators, allowing our simulator to evaluate any external allocator service over the network—and producing 100% identical results when pointed at our own remote allocator service.

**Why this priority**: Proving two-way interoperability guarantees that our allocator is never locked to our simulator and our simulator is never locked to our allocator.

**Independent Test**: Can be fully tested by running `BuildingSimulator` with the remote allocator client pointed at an in-process test server of our own service on `Ariel Tower` and verifying bit-for-bit identical `output.csv` events and `SimulationMetrics` compared to running the same algorithm locally.

**Acceptance Scenarios**:

1. **Given** a running remote allocator service and our `BuildingSimulator`, **When** the simulator runs with the remote client adapter configured for `smart_dd`, **Then** it produces identical `output.csv` events and `SimulationMetrics` as an in-process `SmartDestinationDispatchAllocator` run.
2. **Given** an unreachable remote host, timeout, or malformed response from a remote server, **When** the remote client adapter executes `init`, `update_state`, or `allocate`, **Then** it fails cleanly with an explicit domain allocation error rather than hanging indefinitely or crashing silently.

---

### User Story 3 - Simulation, Workload Generation & Side-by-Side Comparison Gateway (Priority: P2)

A browser dashboard (`006-gui`) or external script queries the gateway to discover available allocation algorithms (seeing `smart_dd` marked as default) and the built-in reference building preset (`Ariel Tower` from `data/example.config.json`), validates custom `SimulationConfig` payloads, generates deterministic `requests.csv` workloads, and runs single-algorithm or multi-algorithm side-by-side simulations (combining local algorithms and optional external remote allocator URLs) returning full `output.csv` events, inline `requests.csv` and `output.csv` text, `SimulationMetrics`, and retry counts in one stateless response.

**Why this priority**: The simulation and comparison gateway powers the upcoming visualization dashboard (`006-gui`) and makes fair algorithm benchmarking accessible without writing Python scripts.

**Independent Test**: Can be fully tested by requesting the algorithm/preset catalogs, generating a deterministic request stream, and executing a side-by-side comparison (`fcfs`, `scan`, `smart_dd`, and an optional remote allocator URL) on `Ariel Tower`, verifying matching metrics and valid inline CSV output.

**Acceptance Scenarios**:

1. **Given** a request for available algorithms and presets, **When** queried, **Then** the gateway returns all registered/discovered algorithms (indicating `smart_dd` as default) and the `Ariel Tower` reference building preset.
2. **Given** a valid `SimulationConfig` and either an explicit request list or generator options, **When** a simulation run is requested without specifying algorithms (or with multiple local algorithms and/or remote allocator URLs), **Then** it defaults to `[smart_dd]` (or runs all selected local and remote targets on the identical workload) and returns events, inline `requests.csv` and `output.csv` text, `SimulationMetrics`, and `re_request_count` per target in one stateless response.

---

### User Story 4 - Contract Log (`output.csv`) Validation & Replay Gateway (Priority: P2)

A user or dashboard uploads any `CONTRACT.md`-compliant `config.json` and `output.csv` (produced either by our simulator or a classmate's simulator) to validate contract compliance, compute standardized `SimulationMetrics` (wait, ride, total journey, completed count, and `ASSIGN`-only unboarded/re-request counts), and receive structured chronological replay data for visualization without re-running the simulation.

**Why this priority**: Supporting external `output.csv` replay enables fair visual inspection and metric verification across any contract-compliant simulator output.

**Independent Test**: Can be fully tested by submitting `Ariel Tower` config + a valid `output.csv` (including `ASSIGN`-only retry rows) and verifying exact metrics and ordered replay data, as well as rejecting malformed or mismatched CSV uploads with clear validation details.

**Acceptance Scenarios**:

1. **Given** a valid `SimulationConfig` and a contract-compliant `output.csv`, **When** submitted to the replay endpoint, **Then** the service validates event-floor consistency and rules, returns standardized `SimulationMetrics`, and returns chronologically ordered event records ready for playback.
2. **Given** an `output.csv` with invalid headers, negative timestamps, unknown elevator IDs, or inconsistent event floors, **When** submitted to the replay endpoint, **Then** the service rejects the payload with a structured client error explaining the violation.

---

### Edge Cases

- **Strict schema & rule rejection**: Unknown properties (`additionalProperties: false`), boolean/non-finite numbers, or violations of Rules 1–8 on any inbound `SimulationConfig`, `ElevatorState`, `Request`, or CSV must return a clear structured client error rather than an opaque internal failure.
- **Session lifecycle errors**: Calling `update_state` or `allocate` with an unknown/closed session ID, or before `init` has been called on that session, or creating a session with an unknown algorithm key, must return an explicit, descriptive client error (including available algorithm keys when an algorithm is unknown).
- **Omitted optional telemetry**: `ElevatorState` payloads without `persons` or `load_kg` must be accepted and forwarded cleanly by both the service and the remote client adapter.
- **Remote client failures**: Unreachable URLs, request timeouts, non-success status codes, or non-contract JSON responses from a remote allocator (whether called directly via `RemoteAllocatorClient` or passed as a remote target into a simulation comparison) must surface as explicit allocation/gateway errors with actionable context without crashing the service.
- **Concurrent sessions & bounds**: Independent sessions must remain isolated under concurrent use, and session capacity/lifecycle limits must prevent unbounded memory growth.
- **Mismatched replay uploads**: An `output.csv` referencing an `elevator_id` or `floor` not present in the accompanying `SimulationConfig` must be rejected cleanly with a clear validation error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The service MUST expose health/status metadata, a catalog of all registered and discovered allocation algorithms (identifying `smart_dd` as the default), and the built-in reference building preset (`Ariel Tower` from `data/example.config.json`).
- **FR-002**: The service MUST expose session-based stateful allocator operations only (no global shared singleton session): create a session (with optional algorithm selection defaulting to `smart_dd`), initialize the session with `SimulationConfig`, update elevator state with `ElevatorState`, allocate a `Request` returning a `Response`, and delete/close the session.
- **FR-003**: Every inbound and outbound `CONTRACT.md` payload (`SimulationConfig`, `ElevatorState`, `Request`, `Response`, `requests.csv`, `output.csv`) MUST be strictly validated against the shared schema (`additionalProperties: false`) and Rules 1–8, returning structured client errors with actionable diagnostics on invalid input.
- **FR-004**: The service MUST maintain strict state isolation across concurrent allocator sessions so simultaneous callers or simulations never interfere.
- **FR-005**: Both the service and the remote client adapter MUST safely support `ElevatorState` payloads where optional `persons` and `load_kg` fields are omitted.
- **FR-006**: The component MUST provide a pluggable remote allocator client implementing the exact contract interface (`init(SimulationConfig)`, `update_state(ElevatorState)`, `allocate(Request) -> Response`) used by `003-simulator`, with configurable timeouts and explicit domain errors on network or protocol failures.
- **FR-007**: The service MUST expose config validation and deterministic request generation capabilities accepting a `SimulationConfig` and generator options and returning validated `Request` records and contract-compliant `requests.csv` text.
- **FR-008**: The service MUST expose single-algorithm and multi-algorithm side-by-side simulation execution accepting a `SimulationConfig` plus either supplied/uploaded requests or generator options, supporting both local registered/discovered algorithms (defaulting to `smart_dd` when no local algorithms or remote targets are provided) and optional external remote allocator URLs (executed via `RemoteAllocatorClient`), and returning inline `requests.csv` text plus per-target chronological events, `output.csv` text, `SimulationMetrics`, and `re_request_count` in a single stateless response.
- **FR-009**: The service MUST expose contract log replay/analysis accepting a `SimulationConfig` and `output.csv` content, validating contract and event-floor consistency, and returning standardized `SimulationMetrics` alongside chronological replay records.
- **FR-010**: All service, routing, and network client code MUST remain strictly isolated inside the `005-api` package; core domain packages (`contract/`, `generator/`, `simulator/`, `allocator/`) MUST retain zero web, HTTP, or GUI dependencies.
- **FR-011**: The service MUST provide interactive machine-readable service documentation and cross-origin browser access readiness so external classmates' tools and `006-gui` can connect without friction.
- **FR-012**: The component MUST provide a runnable server entry point suitable for hosting inside the project container.

### Key Entities

- **AllocatorSession**: Server-managed isolated allocator instance identified by a unique session ID, tracking algorithm key, initialization status, and allocator state.
- **RemoteAllocatorClient**: Pluggable contract-compliant client adapter bridging an external allocator service into any local simulator expecting `init`, `update_state`, and `allocate`.
- **SimulationRunRequest**: Input bundle combining `SimulationConfig`, optional local algorithm list (defaulting to `smart_dd` when no local or remote targets are specified), optional external remote allocator URL targets, optional explicit `Request` list or generator options, and optional simulator options.
- **SimulationRunResult**: Stateless response bundle containing the shared `requests.csv` text and per-target comparison records (target key/label, `SimulationMetrics`, `re_request_count`, event rows, and serialized `output.csv` text).
- **ReplayAnalysisResult**: Validated `output.csv` analysis containing `SimulationMetrics`, building summary, and ordered replay events.
- **ServiceError**: Structured error payload containing an error code, human-readable message, and optional field/validation details.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Running `003-simulator` on `Ariel Tower` through the `RemoteAllocatorClient` connected to our allocator service produces 100% identical `output.csv` events and `SimulationMetrics` as running the same algorithm in-process.
- **SC-002**: 100% of contract schema and semantic rule violations (Rules 1–8, `additionalProperties: false`, invalid `output.csv` headers/floors) are rejected with structured `4xx` client error responses rather than `500` server errors.
- **SC-003**: Side-by-side comparison requests for `fcfs`, `scan`, and `smart_dd` execute on identical generated or uploaded workloads and return deterministic metrics matching headless `004-allocator` benchmarks.
- **SC-004**: Static import inspection confirms zero HTTP/web/network dependencies in `contract/`, `generator/`, `simulator/`, and `allocator/`.
- **SC-005**: All automated unit, integration, and linter checks for `005-api` pass cleanly inside the `smart-elevator-dev` Docker container before starting Component #6 (`gui`).

## Assumptions

- Local/classroom deployment does not require user authentication or multi-tenant permissions on the gateway.
- The service runs inside the `smart-elevator-dev` container (listening on container port `8000`, mapped to host port `8001` via Docker configuration).
- Browser UI rendering, 2D/3D building animation, and interactive charts belong to Component #6 (`006-gui`), which will consume `005-api`.
- Physical microcontroller/wireless hardware integration (ESP32) remains deferred, while the open allocator session endpoints keep the boundary hardware-agnostic.

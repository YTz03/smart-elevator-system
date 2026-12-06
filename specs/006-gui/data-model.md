# Data Model: Interactive 3D Elevator Visualization & Comparison Dashboard (`006-gui`)

**Date**: 2026-12-06  
**Feature**: `006-gui`  
**References**: [`spec.md`](spec.md) · [`contracts/gui-contract.md`](contracts/gui-contract.md)

---

## 1. Client View State (`DashboardState`)

| Field | Type | Description |
| :--- | :--- | :--- |
| `mode` | `"simulate" \| "replay"` | Active top mode switcher tab. |
| `draftConfig` | `SimulationConfig` | Editable `CONTRACT.md` building config (pre-filled from `GET /api/presets` `Ariel Tower`). |
| `availableAlgorithms` | `AlgorithmInfo[]` | Catalog returned by `GET /api/algorithms`. |
| `selectedAlgorithms` | `string[]` | Checked local algorithm keys (defaults to `["smart_dd"]`). |
| `remoteTargets` | `RemoteAllocatorTarget[]` | Optional external HTTP allocator URLs configured in the collapsible drawer. |
| `generatorOptions` | `GeneratorOptionsPayload` | Request count (`num_requests`), `duration_s`, `arrival_mode` (`"uniform" \| "poisson"`). |
| `simulatorOptions` | `SimulatorOptionsPayload` | `avg_person_weight_kg` (default `75.0`). |
| `uploadedRequestsCsv` | `string \| null` | Optional uploaded `requests.csv` text overriding generator. |
| `activeRuns` | `SimulationTargetResult[]` | Current targets rendered side-by-side in 3D and in the metrics bar. |
| `activeRequestsCsv` | `string \| null` | Downloadable `requests.csv` from last `/api/simulate` response. |
| `simTime` | `number` | Current playback timestamp in seconds (`[0, maxTime]`). |
| `maxTime` | `number` | End of current simulation/replay timeline (`>= 10.0`). |
| `running` | `boolean` | `true` when playing, `false` when paused/ended. |
| `speed` | `number` | Playback multiplier (`0.5`, `1`, `2`, `4`, `8`). |

---

## 2. 3D Timeline & Camera Models

- **`ElevatorStopSegment`**:
  - `floor: number`
  - `moveStartT: number`
  - `arriveT: number`
  - `openEndT: number`
  - `closeStartT: number`
  - `departT: number`
- **`ElevatorMotionState`**:
  - `floor: number` (interpolated continuous floor)
  - `doorOpen: number` (`[0.0, 1.0]` door opening ratio)
- **`CameraState`**:
  - `yaw: number` (default `-0.58`)
  - `pitch: number` (clamped `[-0.6, 1.1]`, default `0.28`)
  - `zoom: number` (clamped `[0.55, 1.8]`, default `1.0`)
  - `dragging: boolean`

---

## 3. Comparison Metrics Row (`ComparisonMetricRow`)

Derived directly from `SimulationTargetResult` or `ReplayResponse`:
- `key: string`
- `display_name: string`
- `source: "local" | "remote" | "replay"`
- `avg_wait_s: number`
- `avg_ride_s: number`
- `avg_total_s: number` (primary ranking metric: lowest wins!)
- `max_total_s: number`
- `completed_count: number`
- `retries_or_unboarded: number` (`re_request_count` in Simulate, `metrics.unboarded_count` in Replay)
- `is_winner: boolean` (`true` for lowest `avg_total_s` when `completed_count > 0`)
- `improvement_pct: number | null` (percentage faster than slowest baseline when `>= 2` targets)

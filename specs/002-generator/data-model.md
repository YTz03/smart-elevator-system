# Data Model: Deterministic Request Auto-Generator (`002-generator`)

**Date**: 2026-12-06  
**Feature**: `002-generator`  
**Spec**: [`spec.md`](spec.md)

---

## `ArrivalMode`
- `ArrivalMode = Literal["uniform", "poisson"]`

## `GeneratorOptions` (`options.py`)

Strict configuration object (external to `SimulationConfig`) controlling workload generation. Invalid values raise `ContractValidationError`.

| Field | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `GeneratorOptions.num_requests` | `int \| None` | `None` | When not `None`: must be non-bool integer `>= 0`. When `None`, falls back to `min(default_cap, metadata.occupants)` if `occupants` is set, else `default_fallback_count`. |
| `GeneratorOptions.duration_s` | `float` | `20.0` | Finite non-bool number `> 0.0`. Arrival window is `[0.5, duration_s]` when `duration_s >= 0.5`, else `[0.0, duration_s]`. |
| `GeneratorOptions.arrival_mode` | `ArrivalMode` | `"uniform"` | Must be `"uniform"` or `"poisson"`. |
| `GeneratorOptions.default_cap` | `int` | `100` | Non-bool integer `>= 0`. Maximum requests used by the `occupants` fallback. |
| `GeneratorOptions.default_fallback_count` | `int` | `50` | Non-bool integer `>= 0`. Used when `num_requests is None` and `metadata.occupants is None`. |
| `GeneratorOptions.lobby_ratio` | `float` | `0.5` | Finite non-bool number in `[0.0, 1.0]`. Probability of lobby-centric trip when `lobby_floor` is served by the chosen elevator. |
| `GeneratorOptions.lobby_depart_ratio` | `float` | `0.6` | Finite non-bool number in `[0.0, 1.0]`. Conditional probability that a lobby-centric trip starts at `lobby_floor` (`lobby -> other`). |

---

## Output Entity (Reused from `001-contract`)

- `Request(request_id="R{i}", time_s=..., src=..., dst=...)` sorted ascending by `(time_s, request_id)`.

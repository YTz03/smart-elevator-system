# Public API Contract: `smart_elevator.generator` (`002-generator`)

**Date**: 2026-12-06  
**Feature**: `002-generator`

All public symbols are re-exported from `smart_elevator.generator.__init__`.

---

## 1. Python Library API

| Symbol | Signature | Behavior & Errors |
| :--- | :--- | :--- |
| `ArrivalMode` | `Literal["uniform", "poisson"]` | Supported arrival timing distributions. |
| `GeneratorOptions` | `class GeneratorOptions` | Validated options dataclass/model; raises `ContractValidationError` on invalid bounds/types. |
| `resolve_request_count` | `(config: SimulationConfig, options: GeneratorOptions \| None = None) -> int` | Returns `options.num_requests` if set; else `min(options.default_cap, occupants)` if `metadata.occupants` is set; else `options.default_fallback_count`. |
| `generate_requests` | `(config: SimulationConfig, options: GeneratorOptions \| None = None) -> list[Request]` | Deterministically generates Rule-6-valid `Request` list sorted ascending by `(time_s, request_id)` using `config.seed`. Raises `ContractValidationError` if `count > 0` and no elevator serves `>= 2` floors. |
| `generate_requests_to_csv` | `(config: SimulationConfig, destination: Path \| str \| TextIO, options: GeneratorOptions \| None = None) -> list[Request]` | Calls `generate_requests`, writes UTF-8 `requests.csv` via `write_requests_csv(..., building=config.building)`, and returns the generated requests. |

---

## 2. CLI Entry Point (`python -m smart_elevator.generator`)

```bash
python -m smart_elevator.generator \
  --config <path/to/config.json> \
  --out <path/to/requests.csv> \
  [--num-requests N] \
  [--duration-s D] \
  [--arrival-mode uniform|poisson]
```

- **Exit code `0`**: Valid `config.json`, requests generated and written to `--out`, summary printed to `stdout`.
- **Non-zero exit code**: Missing/invalid config, invalid options, or unservable building; descriptive error printed to `stderr`.

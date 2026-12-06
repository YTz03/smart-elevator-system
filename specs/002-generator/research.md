# Research & Technical Decisions: Deterministic Request Auto-Generator (`002-generator`)

**Date**: 2026-12-06  
**Feature**: `002-generator`  
**Spec**: [`spec.md`](spec.md)

---

## Decision 1: Seeded RNG Isolation (`random.Random(config.seed)`)

- **Decision**: Instantiate a local `random.Random(config.seed)` per `generate_requests` call rather than touching Python's global `random` module state.
- **Rationale**: Guarantees 100% determinism across repeated calls, parallel tests, and multi-algorithm comparisons regardless of external library RNG usage.
- **Alternatives considered**: Global `random.seed(...)` (unsafe under test reordering or concurrent callers).

---

## Decision 2: Rule 6 Reachability Guarantee in Zoned/Express Buildings

- **Decision**: Precompute `eligible_elevators = [sorted(e.served_floors()) for e in config.building.elevators if len(e.served_floors()) >= 2]`. For each request, select an elevator floor list via `rng.choice(eligible_elevators)` and sample `(src, dst)` strictly from that single elevator's served floors.
- **Rationale**: In heterogeneous/zoned buildings (e.g., `Ariel Tower` where `E2` skips floors `1..9`), sampling `(src, dst)` from `building.all_floors()` could generate unreachable pairs. Sampling from a single elevator's served floors guarantees `src != dst` and at least one eligible elevator for 100% of requests (Rule 6) with zero retry loops.
- **Alternatives considered**: Rejection sampling over `building.all_floors()` (wasteful and can hang on sparse zoned buildings).

---

## Decision 3: Uniform Default vs. Conditioned Poisson Arrival Timing

- **Decision**:
  - Compute `start_s = 0.5 if options.duration_s >= 0.5 else 0.0`.
  - `"uniform"` (default): draw `count` timestamps independently from `rng.uniform(start_s, options.duration_s)`, then sort and round to 2 decimals.
  - `"poisson"`: draw `count + 1` exponential gaps via `rng.expovariate(1.0)` and map the first `count` normalized cumulative sums into `[start_s, options.duration_s]`, rounded to 2 decimals.
- **Rationale**: A homogeneous Poisson process conditioned on `N` events in `[a, b]` has arrival times distributed identically to order statistics of `N` Uniform/normalized exponential gaps — producing natural bursts and quiet gaps without ever exceeding `duration_s` or clamping at the boundary, while keeping exact request count `N`.
- **Alternatives considered**: Stepping `t += rng.expovariate(rate)` until `t > duration_s` (produces variable request counts instead of exact `num_requests`).

---

## Decision 4: Reuse `001-contract` & Zero New Dependencies

- **Decision**: Use `smart_elevator.contract` (`SimulationConfig`, `Request`, `ContractValidationError`, `parse_simulation_config`, `validate_request_for_building`, `write_requests_csv`) and Python stdlib `argparse` for `python -m smart_elevator.generator`.
- **Rationale**: Zero new dependencies, strict `CONTRACT.md` Section 11 CSV compliance, and zero coupling to `simulator`, `allocator`, `api`, or `gui`.
- **Alternatives considered**: `click` / `typer` (unnecessary external CLI dependency).

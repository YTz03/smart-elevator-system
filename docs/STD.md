# Software Test Description (STD)
## Smart Elevator System

**Version:** 3.0  
**Test Suite Result:** **73 / 73 Passing** (`2.48s` via `docker compose exec -T dev uv run pytest -q`)  
**Test Plan:** [STP.md](file:///Users/jonathantzfania/Desktop/smart-elevator-system/docs/STP.md)

---

## 1. Test Inventory by Component (`17` Test Files, `73` Tests)

### 1.1 Smoke (`tests/test_smoke.py` — 2 Tests)
- `test_subpackages_importable`
- `test_core_dependencies_available`

### 1.2 Contract (`tests/contract/` — 21 Tests)
- [test_csv_io.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/contract/test_csv_io.py) (`4`): `test_requests_csv_round_trip_and_auto_sort`, `test_empty_header_only_csv_files`, `test_requests_csv_rejects_bad_headers_duplicates_and_rule6`, `test_output_csv_round_trip_with_assign_only_and_validation`
- [test_metrics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/contract/test_metrics.py) (`3`): `test_compute_metrics_contract_example_and_unboarded`, `test_compute_metrics_empty_and_multi_request_aggregates`, `test_compute_metrics_rejects_invalid_sequences_duplicates_and_negative_times`
- [test_models_and_rules.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/contract/test_models_and_rules.py) (`14`): `test_parse_example_config_valid`, `test_reject_additional_properties_at_every_level`, `test_reject_booleans_and_non_finite_numbers`, `test_rule1_duplicate_elevator_ids`, `test_rule2_elevator_floors_subset_of_building`, `test_rule3_initial_floor_in_elevator_floors`, `test_rule4_floor_range_max_ge_min_and_single_floor`, `test_rule5_boarding_time_min_le_mean`, `test_rule6_request_src_ne_dst_and_reachability`, `test_rule7_lobby_floor_in_building`, `test_rule8_response_matches_request_and_eligible_elevator`, `test_elevator_state_optional_sensors_and_express_bounds`, `test_output_csv_row_event_floor_consistency`, `test_fail_fast_diagnostics_and_zero_http_gui_dependencies`

### 1.3 Generator (`tests/generator/` — 9 Tests)
- [test_cli.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/generator/test_cli.py) (`2`): `test_cli_generates_valid_requests_csv`, `test_cli_returns_nonzero_on_invalid_inputs`
- [test_generator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/generator/test_generator.py) (`7`): `test_determinism_same_seed_vs_different_seed`, `test_count_fallback_and_explicit_override`, `test_rule6_compliance_on_disjoint_zoned_building`, `test_uniform_and_poisson_arrival_modes_and_short_duration`, `test_lobby_traffic_presence`, `test_single_floor_building_and_invalid_options_fail_fast`, `test_csv_export_round_trip_and_zero_http_gui_dependencies`

### 1.4 Simulator (`tests/simulator/` — 13 Tests)
- [test_engine.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/simulator/test_engine.py) (`8`): `test_single_passenger_exact_kinematics_and_door_timestamps`, `test_online_live_elevator_state_reported_during_motion`, `test_capacity_max_persons_triggers_retry_and_completes`, `test_capacity_max_weight_triggers_retry_and_empty_car_heavy_guard`, `test_retry_safety_cap_raises_allocation_error`, `test_arrivals_while_doors_opening_and_closing_at_src`, `test_empty_requests_determinism_express_and_csv_roundtrip`, `test_rule6_and_rule8_failures_and_zero_http_gui_deps`
- [test_kinematics.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/simulator/test_kinematics.py) (`2`): `test_travel_time_triangular_and_trapezoidal`, `test_position_at_time_symmetry_and_bounds`
- [test_look_car.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/simulator/test_look_car.py) (`3`): `test_look_inserts_4_to_5_while_moving_2_to_3`, `test_look_reverses_without_visiting_building_extremes`, `test_express_car_mid_transit_reports_building_floor_and_served_queue`

### 1.5 Allocator (`tests/allocator/` — 14 Tests)
- [test_allocators.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/allocator/test_allocators.py) (`9`): `test_rule8_none_sensors_bursts_and_all_full_fallback` (parametrized across `FCFSAllocator`, `SCANAllocator`, `SmartDestinationDispatchAllocator`), `test_smart_dd_invalid_options_and_determinism`, `test_smart_dd_accurate_trajectory_model_and_idle_split`, `test_smart_dd_burst_capacity_awareness_prevents_herding`, `test_smart_dd_beats_baselines_across_traffic_regimes`, `test_smart_dd_beats_fcfs_and_scan_on_ariel_tower`, `test_core_allocators_have_zero_simulator_http_gui_imports`
- [test_benchmark_and_cli.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/allocator/test_benchmark_and_cli.py) (`2`): `test_run_benchmark_default_and_table_formatting`, `test_cli_default_all_requests_and_error`
- [test_registry.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/allocator/test_registry.py) (`3`): `test_default_algorithm_and_builtins`, `test_algorithms_dir_auto_discovers_drop_in_files`, `test_custom_registration_and_plugin_discovery`

### 1.6 API (`tests/api/` — 8 Tests)
- [test_allocator_api.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/api/test_allocator_api.py) (`2`): `test_allocator_session_lifecycle_default_smart_dd_and_omitted_sensors`, `test_session_isolation_limits_and_validation_errors`
- [test_remote_client.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/api/test_remote_client.py) (`2`): `test_remote_client_produces_identical_simulation_to_in_process`, `test_remote_client_validation_and_error_handling`
- [test_simulation_and_replay_api.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/api/test_simulation_and_replay_api.py) (`4`): `test_meta_catalogs_validate_and_generate_requests`, `test_simulate_local_and_remote_side_by_side_and_error_cases`, `test_replay_validation_and_metrics`, `test_openapi_cors_and_core_packages_have_zero_web_dependencies`

### 1.7 GUI (`tests/gui/` — 3 Tests)
- [test_gui.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/gui/test_gui.py) (`3`): `test_gui_routes_static_assets_and_zero_cdn_dependencies`, `test_gui_app_preserves_api_docs_simulation_and_replay`, `test_core_and_api_packages_have_zero_gui_imports`

### 1.8 ESP32 Edge (`tests/esp32/` — 3 Tests)
- [test_esp32_allocator.py](file:///Users/jonathantzfania/Desktop/smart-elevator-system/tests/esp32/test_esp32_allocator.py) (`3`): `test_esp32_smart_dd_has_zero_third_party_imports`, `test_esp32_smart_dd_exact_parity_with_pc_allocator`, `test_esp32_http_server_end_to_end_with_remote_allocator_client`

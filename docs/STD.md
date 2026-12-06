# Software Test Descriptions (STD)

## STD Master Traceability Table (25 / 25 Passing)

| ID | Test File | Test Function | Sent To | Expected Output | Status |
|---|---|---|---|---|---|
| TC-01 | `test_smoke.py` | `test_subpackages_importable` | `importlib.import_module` | All 7 packages import cleanly | PASS |
| TC-02 | `test_smoke.py` | `test_core_dependencies_available` | `pydantic`, `jsonschema` | Pydantic v2 + Draft202012Validator | PASS |
| TC-03 | `test_contract.py` | `test_parse_example_config_valid` | `parse_simulation_config` | Valid `SimulationConfig` (`seed=42`) | PASS |
| TC-04 | `test_contract.py` | `test_reject_additional_properties` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-05 | `test_contract.py` | `test_reject_duplicate_elevator_ids` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-06 | `test_contract.py` | `test_reject_elevator_floors_outside_building` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-07 | `test_contract.py` | `test_reject_invalid_initial_floor` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-08 | `test_contract.py` | `test_reject_inverted_floor_range` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-09 | `test_contract.py` | `test_reject_boarding_min_gt_mean` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-10 | `test_contract.py` | `test_reject_request_src_equals_dst` | `parse_request` | Raises `ContractValidationError` | PASS |
| TC-11 | `test_contract.py` | `test_reject_lobby_floor_outside_building` | `parse_simulation_config` | Raises `ContractValidationError` | PASS |
| TC-12 | `test_contract.py` | `test_reject_ineligible_elevator_in_response` | `parse_response` | Raises `ContractValidationError` | PASS |
| TC-13 | `test_contract.py` | `test_parse_elevator_state_and_output_row` | `parse_elevator_state`, `parse_output_csv_row` | Validated models | PASS |
| TC-14 | `test_api_bridge.py` | `test_stub_allocator_conforms_to_protocol` | `AllocatorProtocol` | `isinstance` is `True` | PASS |
| TC-15 | `test_api_bridge.py` | `test_end_to_end_stub_simulation_over_json_bridge` | `StubSimulator.run` | 6 valid `OutputCsvRow`s | PASS |
| TC-16 | `test_api_bridge.py` | `test_bridge_rejects_allocate_before_configure` | `JsonAllocatorBridge.allocate_json` | Raises `AllocationError` | PASS |
| TC-17 | `test_api_bridge.py` | `test_bridge_catches_invalid_allocator_response` | `JsonAllocatorBridge.allocate_json` | Raises `ContractValidationError` | PASS |
| TC-18 | `test_fcfs_and_people.py` | `test_discover_algorithms_finds_fcfs_in_algorithms_folder` | `discover_algorithms` | Finds `FCFS (Shortest Queue)` | PASS |
| TC-19 | `test_fcfs_and_people.py` | `test_people_requests_scale_and_are_deterministic` | `generate_people_requests` | 1:1 scaling within `horizon_s`, deterministic by `seed` | PASS |
| TC-20 | `test_fcfs_and_people.py` | `test_fcfs_allocator_and_basic_simulator_over_json_api` | `BasicSimulator.run` | `ASSIGN < PICKUP < DROPOFF` per request | PASS |
| TC-21 | `test_fcfs_and_people.py` | `test_seed_controls_door_and_travel_timings_deterministically` | `BasicSimulator.run` | Same seed identical; different seed varies | PASS |
| TC-22 | `test_fcfs_and_people.py` | `test_multi_algorithm_comparison_runs_all_plugins_on_same_seed` | `run_all_algorithms_from_config` | Runs all plugins on identical seed/workload | PASS |
| TC-23 | `test_gui_smoke.py` | `test_basic_gui_server_boots_and_serves_state` | `create_server` | HTTP 200 on `/` and `/api/state` | PASS |
| TC-24 | `test_gui_smoke.py` | `test_post_simulate_updates_building_and_rejects_invalid_contract` | `POST /api/simulate` | HTTP 200 valid; HTTP 400 invalid | PASS |
| TC-25 | `test_gui_smoke.py` | `test_simulation_adapts_to_varied_contract_json_parameters` | `POST /api/simulate`, `GET /api/state` | State updates cleanly across multiple configs | PASS |

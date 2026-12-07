| check | result |
|---|---|
| manifest rows | 214 |
| rows whose node ID collects in the declared-mode pin run | 195 |
| rows whose node ID does not collect | 16 |
| rows with a null node ID | 3 |
| rows whose `junit_id` equals the module-qualified node ID | 211 |
| rows whose `junit_id` differs | 0 |
| rows with both IDs null | 3 |
| collected nodes in the run | 2797 |
| named nodes that passed / failed / errored / skipped | 195 / 0 / 0 / 0 |
| files the manifest names | 12 (7 present on the pin, 5 absent) |
| named files that collect nodes the manifest does not name | 1 |

Status x verdict:

| manifest status | collects | does not collect | null node ID |
|---|---:|---:|---:|
| `absent_on_frozen_baseline` | 0 | 16 | 0 |
| `collected_on_frozen_baseline` | 195 | 0 | 0 |
| `pending_node_id` | 0 | 0 | 3 |

Files named by the manifest but absent from the pin:

- `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py`
- `tests/harness/test_harness_integrity.py`
- `tests/harness/test_subprocess_gate_integrity.py`
- `tests/test_agent22_http_verification_authority.py`
- `tests/test_ci_reproducibility_contract.py`

Nodes collected in a manifest-named file that the manifest does not name:

- `tests/test_issue18_audit_regressions.py`: 1
  - `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]`

Skips in this run and the manifest's skip policy:

| skipped node | policy |
|---|---|
| `tests/smoke/test_live_provider.py::test_live_provider_full_path` | sole_release_allowed_skip |
| `tests/test_capabilities.py::test_escape_via_symlink_blocked` | forbidden_release_pattern |
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | forbidden_release_pattern |

Reference heads named by the manifest (existence checked in the tree under test only):

- `frozen_baseline`: `5c505a413de867d485a53ad8d66da5bd097cb9c2`
- `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
- `pr30_base_proposal`: `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`
- `pr52_agent30`: `caf85af9`
- `pr57_agent22`: `7fdb1b95`
- `pr58_agent19`: `cdfd4985`
- `pr59_agent29`: `85f2eda4`
- `pr62_canonical_candidate_measured`: `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`

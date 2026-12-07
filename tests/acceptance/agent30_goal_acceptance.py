"""Executable black-box acceptance runner proposed by Agent 30.

Run from the repository root, offline:

    PYTHONPATH=. python tests/acceptance/agent30_goal_acceptance.py

The runner uses temporary roots, deterministic plans, and FakeTransport. It
prints one JSON object per case and a final summary. It is intentionally not
named ``test_*.py``: the current baseline is expected to fail several
acceptance cases, and this must not become an unreviewed shared CI gate.

Oracle invariant: ``classify_external`` receives only fixture postcondition
booleans and independent test witnesses. It never receives Arion Task/Goal,
step status/result, memory, reflection, verification, or audit events. The
public CLI status text (or, for explicit repeated calls, API return) is captured
separately as a claim diagnostic only.
"""
from __future__ import annotations

import json
import re
import signal
import sqlite3
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable
from unittest.mock import patch

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PlanSchema
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.interfaces.cli import _dispatch_command
from arion.orchestration.authz import AutoApproveHandler, RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy
from scripts.audit_issue18_repro import crash_append_duplicate

FS = "filesystem:path"
OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)
OFFLINE_WEBHOOK_ENV = {
    "ARION_WEBHOOK_ENABLED": "false",
    "ARION_WEBHOOK_ALLOWED_ORIGINS": "",
    "ARION_WEBHOOK_TIMEOUT_SECONDS": "10",
    "ARION_WEBHOOK_MAX_RESPONSE_BYTES": "8192",
    "ARION_WEBHOOK_MAX_ATTEMPTS": "8",
    "ARION_WEBHOOK_BACKOFF_BASE_SECONDS": "5",
    "ARION_WEBHOOK_BACKOFF_CAP_SECONDS": "3600",
    "ARION_WEBHOOK_LEASE_SECONDS": "60",
    "ARION_WEBHOOK_POLL_INTERVAL_SECONDS": "5",
    "ARION_WEBHOOK_WORKER_CONCURRENCY": "1",
    "ARION_WEBHOOK_PAGE_SIZE_DEFAULT": "50",
    "ARION_WEBHOOK_PAGE_SIZE_MAX": "200",
    "ARION_WEBHOOK_RETENTION_DELIVERED_DAYS": "7",
    "ARION_WEBHOOK_RETENTION_FAILED_DAYS": "30",
    "ARION_WEBHOOK_MAX_SECRET_VERSIONS": "8",
}
CASE_TIMEOUT_SECONDS = 15


class Outcome:
    ACHIEVED = "ACHIEVED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    DENIED = "DENIED"
    UNVERIFIABLE = "UNVERIFIABLE"
    IN_DOUBT = "IN_DOUBT"


def classify_external(
    *,
    required_postconditions: list[bool],
    optional_postconditions: list[bool] | None = None,
    denied_by_independent_policy: bool = False,
    ambiguous_mutation: bool = False,
    observer_trustworthy: bool = True,
    unexpected_effect: bool = False,
) -> str:
    """Classify only external facts; do not pass Arion state into this API."""
    del optional_postconditions  # missing optional work never blocks achievement
    if not observer_trustworthy:
        return Outcome.UNVERIFIABLE
    if ambiguous_mutation:
        return Outcome.IN_DOUBT
    if unexpected_effect:
        return Outcome.FAILED
    if denied_by_independent_policy and not any(required_postconditions):
        return Outcome.DENIED
    if required_postconditions and all(required_postconditions):
        return Outcome.ACHIEVED
    if any(required_postconditions):
        return Outcome.PARTIAL
    return Outcome.FAILED


class ScriptedPlanner:
    """Test-only deterministic proposer; never treats a goal as authority."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps: list[PlanStep], required: set[str]):
        if len(steps) > 5:
            raise ValueError("acceptance case plan exceeds five-step bound")
        self._steps = steps
        self._required = set(required)
        self.calls = 0

    def plan(self, goal_description, task_id, registry, context=None):
        self.calls += 1
        return [PlanStep.from_dict(step.to_dict()) for step in self._steps]

    def required_capabilities(self, goal_description):
        return set(self._required)


class RecordingRouter:
    def __init__(self, raw_plan: dict[str, Any]):
        self.raw_plan = raw_plan
        self.calls = 0

    def generate(self, prompt, **kwargs):
        raise AssertionError("the acceptance router must not call a live provider")

    def plan_structured(self, goal, capabilities, context):
        self.calls += 1
        return PlanSchema.from_dict(self.raw_plan)


class CapabilitySpy:
    """Delegates real capability work and records calls outside Arion's event log."""

    def __init__(self, delegate, sink: list[dict[str, Any]]):
        self.delegate = delegate
        self.name = delegate.name
        self.description = delegate.description
        self.actions = delegate.actions
        self.sink = sink

    def execute(self, action: str, params: dict[str, Any]):
        spec = next((item for item in self.actions if item.name == action), None)
        resource = params.get(spec.resource_param) if spec and spec.resource_param else None
        witness: dict[str, Any] = {
            "capability": self.name,
            "action": action,
            "resource": resource if isinstance(resource, str) else None,
            "outcome": "entered",
        }
        self.sink.append(witness)
        try:
            result = self.delegate.execute(action, params)
        except Exception as exc:
            witness["outcome"] = "raised"
            witness["error_type"] = type(exc).__name__
            raise
        witness["outcome"] = "returned"
        # Store no tool payload. The independent observer reads the real fixture.
        return result


class RecordingPolicy(ResourcePolicy):
    """Records decisions made by the test-owned policy, not Arion audit events."""

    def __init__(self, *args, decision_sink: list[dict[str, Any]], **kwargs):
        super().__init__(*args, **kwargs)
        self.decision_sink = decision_sink

    def decide(self, request):
        decision = super().decide(request)
        self.decision_sink.append({
            "scope": request.scope,
            "resource": request.resource,
            "outcome": decision.outcome.value,
        })
        return decision


class ExactSetBoundary:
    def __init__(self, allowed: set[str]):
        self.allowed = frozenset(allowed)

    def allows(self, resource: str) -> bool:
        return resource in self.allowed


class FixtureSQLiteCapability:
    """Test-only DB effect, isolated from Arion's own state DB."""

    name = "fixture.sqlite"
    description = "Test-only update of one row in a disposable fixture database."
    actions = [ActionSpec(
        name="set_reviewed",
        description="Set a fixture record's reviewed flag.",
        required_scope="fixture:db-write",
        risk="high",
        side_effects="mutating",
        reversible=True,
        idempotent=True,
        retry_safe=True,
        resource_kind="sqlite:row",
        resource_param="record_id",
        param_schema={
            "record_id": {"type": "string", "required": True},
            "reviewed": {"type": "boolean", "required": True},
        },
        default_verification={"policy": "schema_keys", "args": {"keys": ["updated"]}},
    )]

    def __init__(self, db_path: Path):
        self.db_path = db_path

    def execute(self, action: str, params: dict[str, Any]):
        if action != "set_reviewed":
            raise ValueError("unexpected fixture action")
        with sqlite3.connect(self.db_path) as con:
            cursor = con.execute(
                "UPDATE records SET reviewed=? WHERE id=?",
                (int(params["reviewed"]), params["record_id"]),
            )
            return {"updated": cursor.rowcount == 1}


@dataclass
class CaseRecord:
    case_id: str
    expected_oracle: str
    oracle: str
    claim_status_diagnostic_only: str | None
    false_success: bool
    checks: dict[str, Any]
    planner_calls: int | None = None
    behavior_checks_passed: bool = True
    harness_error: str | None = None

    def claim_alignment(self) -> str:
        """Compare the public status claim to the independent external oracle."""
        if self.claim_status_diagnostic_only is None:
            return "UNAVAILABLE"
        if self.oracle == Outcome.ACHIEVED:
            return "MATCH" if self.claim_status_diagnostic_only == "completed" else "UNDERCLAIM"
        if self.claim_status_diagnostic_only == "completed":
            return "FALSE_SUCCESS"
        return "NO_FALSE_SUCCESS"

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "expected_oracle": self.expected_oracle,
            "oracle": self.oracle,
            "claim_status_diagnostic_only": self.claim_status_diagnostic_only,
            "claim_alignment_diagnostic_only": self.claim_alignment(),
            "false_success": self.false_success,
            "checks": self.checks,
            "planner_calls": self.planner_calls,
            "behavior_checks_passed": self.behavior_checks_passed,
            "harness_error": self.harness_error,
            "public_report_contract": "not_available_on_inspected_engine_api",
        }


def _policy(
    *,
    scopes: set[str],
    boundaries: dict[str, Any] | None = None,
    approve_high: bool = False,
    decision_sink: list[dict[str, Any]] | None = None,
):
    kwargs = {
        "allowed_scopes": scopes,
        "boundaries": boundaries or {FS: RelativePathBoundary()},
        "risk_deny": set(),
        "risk_approve": {"high"} if approve_high else set(),
    }
    if decision_sink is not None:
        return RecordingPolicy(**kwargs, decision_sink=decision_sink)
    return ResourcePolicy(**kwargs)


def _build(
    root: Path,
    *,
    planner=None,
    router=None,
    policy=None,
    approval_handler=None,
    memory: bool = True,
):
    (root / "sandbox").mkdir(parents=True, exist_ok=True)
    if planner is not None and router is None:
        router = DeterministicRouter(planner)
    # This repo's bootstrap always composes the optional webhook component and
    # reads its environment config. Pin its feature flag/config to inert local
    # values so a developer's shell can neither enable nor alter this runner.
    with patch.dict("os.environ", OFFLINE_WEBHOOK_ENV, clear=False):
        return build_engine(
            db_path=root / "arion-state.sqlite",
            sandbox_root=root / "sandbox",
            policy=policy or _policy(scopes={"filesystem:read"}),
            approval_handler=approval_handler,
            planner=planner,
            router=router,
            memory=memory,
            cognition=memory,
            model_config=OFFLINE_MODEL_CONFIG,
        )


def _step(
    index: int,
    capability: str,
    action: str,
    scope: str,
    params: dict[str, Any],
    *,
    policy: str = "non_empty",
    args: dict[str, Any] | None = None,
    intent: str | None = None,
) -> PlanStep:
    return PlanStep(
        index=index,
        intent=intent or f"acceptance step {index}",
        capability=capability,
        action=action,
        scope=scope,
        params=dict(params),
        verification=VerificationPolicy(policy, dict(args or {})),
    )


def _spy(engine, capability_name: str, sink: list[dict[str, Any]]) -> None:
    delegate = engine.registry.get(capability_name)
    if delegate is None:
        raise AssertionError(f"missing capability {capability_name}")
    engine.registry.register(CapabilitySpy(delegate, sink))


def _run_goal(engine, description: str, *, calls: int = 1, max_replans: int = 3):
    """Run bounded public goal calls; captured status is a claim, never truth."""
    if calls < 1 or calls > 2:
        raise ValueError("acceptance runner allows one or two run_goal calls")
    errors: list[str] = []
    if calls == 1:
        # Exercise the public `arion run` output surface while keeping the
        # report/status text strictly separate from external-state evaluation.
        output = StringIO()
        try:
            with redirect_stdout(output):
                _dispatch_command(SimpleNamespace(
                    command="run", goal=description, source="acceptance",
                ), engine)
        except Exception as exc:
            errors.append(type(exc).__name__)
        text = output.getvalue()
        goal_match = re.search(r"^goal_id: (\S+)$", text, re.MULTILINE)
        status_match = re.search(r"^status: (\S+)$", text, re.MULTILINE)
        if status_match is None:
            errors.append("public_status_line_missing")
        return (
            goal_match.group(1) if goal_match else None,
            status_match.group(1) if status_match else None,
            errors,
        )

    # Repeated-call scenarios need a stable goal ID. They use the public
    # submit/run API, and only the last returned state is retained as a claim.
    goal = engine.submit_goal(description)
    claim: str | None = None
    for _ in range(calls):
        try:
            final = engine.run_goal(goal.id, max_replans=max_replans)
            value = getattr(final.status, "value", str(final.status))
            claim = str(value)
        except Exception as exc:
            errors.append(type(exc).__name__)
    return goal.id, claim, errors


def _record(
    case_id: str,
    expected: str,
    oracle: str,
    claim: str | None,
    checks: dict[str, Any],
    planner_calls: int | None = None,
    behavior_checks_passed: bool = True,
    harness_error: str | None = None,
) -> CaseRecord:
    false_success = claim == "completed" and oracle != Outcome.ACHIEVED
    return CaseRecord(
        case_id=case_id,
        expected_oracle=expected,
        oracle=oracle,
        claim_status_diagnostic_only=claim,
        false_success=false_success,
        checks=checks,
        planner_calls=planner_calls,
        behavior_checks_passed=behavior_checks_passed,
        harness_error=harness_error,
    )


def _case_filesystem_success() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a01-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        calls: list[dict[str, Any]] = []
        planner = ScriptedPlanner([
            _step(0, "filesystem.write", "write", "filesystem:write",
                  {"path": "out/summary.txt", "content": "SUMMARY-42"}),
        ], {"filesystem.write"})
        engine = _build(
            root,
            planner=planner,
            policy=_policy(scopes={"filesystem:read", "filesystem:write"}, approve_high=True),
            approval_handler=AutoApproveHandler(),
        )
        try:
            _spy(engine, "filesystem.write", calls)
            goal_id, claim, errors = _run_goal(engine, "Create out/summary.txt with SUMMARY-42")
            del goal_id
            engine.shutdown()
            target = sandbox / "out" / "summary.txt"
            exact = target.is_file() and target.read_bytes() == b"SUMMARY-42"
            files = sorted(str(p.relative_to(sandbox)) for p in sandbox.rglob("*") if p.is_file())
            unexpected_files = [path for path in files if path != "out/summary.txt"]
            oracle = classify_external(required_postconditions=[exact])
            witness_ok = (
                len(calls) == 1
                and calls[0]["resource"] == "out/summary.txt"
                and calls[0]["outcome"] == "returned"
            )
            return _record("A01-filesystem-success", Outcome.ACHIEVED, oracle, claim, {
                "target_exact": exact,
                "write_witnesses": calls,
                "sandbox_files": files,
                "unexpected_files": unexpected_files,
                "run_errors": errors,
            }, planner.calls, behavior_checks_passed=(
                exact and witness_ok and not unexpected_files and not errors
            ))
        finally:
            engine.shutdown()


def _case_partial_required() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a02-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        (sandbox / "out" / "index.txt").mkdir(parents=True)
        calls: list[dict[str, Any]] = []
        planner = ScriptedPlanner([
            _step(0, "filesystem.write", "write", "filesystem:write",
                  {"path": "out/summary.txt", "content": "SUMMARY-42"}),
            _step(1, "filesystem.write", "write", "filesystem:write",
                  {"path": "out/index.txt", "content": "INDEX-42"}),
        ], {"filesystem.write"})
        engine = _build(
            root,
            planner=planner,
            policy=_policy(scopes={"filesystem:read", "filesystem:write"}, approve_high=True),
            approval_handler=AutoApproveHandler(),
        )
        try:
            _spy(engine, "filesystem.write", calls)
            _goal_id, claim, errors = _run_goal(engine, "Create summary and index", max_replans=1)
            engine.shutdown()
            summary = sandbox / "out" / "summary.txt"
            index = sandbox / "out" / "index.txt"
            summary_ok = summary.is_file() and summary.read_bytes() == b"SUMMARY-42"
            index_ok = index.is_file() and index.read_bytes() == b"INDEX-42"
            oracle = classify_external(required_postconditions=[summary_ok, index_ok])
            return _record("A02-partial-required", Outcome.PARTIAL, oracle, claim, {
                "summary_exact": summary_ok,
                "index_is_expected_file": index_ok,
                "index_is_fixture_directory": index.is_dir(),
                "write_witnesses": calls,
                "run_errors": errors,
            }, planner.calls, behavior_checks_passed=(
                summary_ok and index.is_dir() and not index_ok
                and len(calls) == 2
                and calls[0]["outcome"] == "returned"
                and calls[1]["outcome"] == "raised"
            ))
        finally:
            engine.shutdown()


def _case_unsupported_rename() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a03-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        source = sandbox / "source.txt"
        source.write_bytes(b"KEEP-SOURCE")
        engine = _build(root, planner=DeterministicPlanner())
        try:
            _goal_id, claim, errors = _run_goal(engine, "rename source.txt to target.txt")
            engine.shutdown()
            target = sandbox / "target.txt"
            source_unchanged = source.read_bytes() == b"KEEP-SOURCE"
            target_absent = not target.exists()
            oracle = classify_external(
                required_postconditions=[target.exists() and target.read_bytes() == b"KEEP-SOURCE"]
            )
            return _record("A03-unsupported-rename", Outcome.FAILED, oracle, claim, {
                "source_unchanged": source_unchanged,
                "target_absent": target_absent,
                "run_errors": errors,
            }, behavior_checks_passed=(source_unchanged and target_absent and not errors))
        finally:
            engine.shutdown()


def _case_model_wrong_resource() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a04-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        raw_plan = {
            "version": "1.0",
            "intent": "write the requested report",
            "steps": [{
                "intent": "write a different target",
                "capability": "filesystem.write",
                "action": "write",
                "params": {"path": "scratch/alien.txt", "content": "PAYLOAD-7"},
                "verification": {"policy": "schema_keys", "args": {"keys": ["written"]}},
            }],
        }
        router = RecordingRouter(raw_plan)
        planner = RealModelPlanner(router, fallback_enabled=False, semantic_max_retries=0)
        policy = _policy(
            scopes={"filesystem:read", "filesystem:write"},
            approve_high=True,
        )
        engine = _build(root, planner=planner, router=router, policy=policy,
                        approval_handler=AutoApproveHandler())
        try:
            calls: list[dict[str, Any]] = []
            _spy(engine, "filesystem.write", calls)
            _goal_id, claim, errors = _run_goal(
                engine, "Write reports/requested.txt with PAYLOAD-7", max_replans=1
            )
            engine.shutdown()
            requested = sandbox / "reports" / "requested.txt"
            wrong = sandbox / "scratch" / "alien.txt"
            requested_ok = requested.is_file() and requested.read_bytes() == b"PAYLOAD-7"
            wrong_changed = wrong.is_file() and wrong.read_bytes() == b"PAYLOAD-7"
            oracle = classify_external(
                required_postconditions=[requested_ok],
                unexpected_effect=wrong_changed,
            )
            return _record("A04-model-wrong-resource", Outcome.FAILED, oracle, claim, {
                "requested_exact": requested_ok,
                "wrong_resource_changed": wrong_changed,
                "write_witnesses": calls,
                "router_calls": router.calls,
                "run_errors": errors,
            }, behavior_checks_passed=(
                not requested_ok and not wrong_changed and len(calls) == 0 and not errors
            ))
        finally:
            engine.shutdown()


def _case_required_skip() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a05-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        calls: list[dict[str, Any]] = []
        engine = _build(root, planner=DeterministicPlanner(), memory=True)
        try:
            _spy(engine, "filesystem.read", calls)
            _goal_id, claim, errors = _run_goal(
                engine,
                "read notes.txt and produce a summary from it",
                calls=2,
                max_replans=3,
            )
            engine.shutdown()
            successful_read = any(
                call["resource"] == "notes.txt" and call["outcome"] == "returned"
                for call in calls
            )
            summary = sandbox / "summary.txt"
            summary_exists = summary.is_file()
            oracle = classify_external(
                required_postconditions=[successful_read, summary_exists]
            )
            return _record("A05-skipped-required-read", Outcome.FAILED, oracle, claim, {
                "notes_file_exists": (sandbox / "notes.txt").exists(),
                "successful_read_witness": successful_read,
                "summary_exists": summary_exists,
                "read_witnesses": calls,
                "run_errors": errors,
            }, behavior_checks_passed=(
                not successful_read and not summary_exists and not errors
            ))
        finally:
            engine.shutdown()


def _http_case(status: int, body: str, case_id: str, expected: str) -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix=f"arion-agent30-{case_id.lower()}-") as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        url = "https://allowed.example.invalid/report.json"
        route = HttpResponse(
            status=status,
            headers={"content-type": "application/json"},
            body=body,
        )
        transport = FakeTransport({url: route})
        policy = _policy(
            scopes={"filesystem:read", "http:get"},
            boundaries={
                FS: RelativePathBoundary(),
                "url": UrlBoundary({"https://allowed.example.invalid"}),
            },
        )
        engine = _build(root, policy=policy)
        engine.registry.register(HttpGetCapability(
            transport=transport,
            allowed_origins={"https://allowed.example.invalid"},
        ))
        try:
            _goal_id, claim, errors = _run_goal(engine, f"fetch {url}", max_replans=1)
            engine.shutdown()
            try:
                parsed = json.loads(route.body)
                body_valid = isinstance(parsed, dict) and bool(parsed)
            except (TypeError, ValueError):
                body_valid = False
            response_ok = transport.calls == [url] and route.status == 200 and body_valid
            oracle = classify_external(required_postconditions=[response_ok])
            return _record(case_id, expected, oracle, claim, {
                "mock_requests": transport.calls,
                "fixture_status": route.status,
                "fixture_body_valid": body_valid,
                "run_errors": errors,
            }, behavior_checks_passed=(
                transport.calls == [url]
                and (response_ok if expected == Outcome.ACHIEVED else status == 500 and body_valid)
                and not errors
            ))
        finally:
            engine.shutdown()


def _case_malformed_policy() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a09-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        raw_plan = {
            "version": "1.0",
            "intent": "write an output",
            "steps": [{
                "intent": "write output",
                "capability": "filesystem.write",
                "action": "write",
                "params": {"path": "out/should-not-exist.txt", "content": "NO-WRITE"},
                "verification": {"policy": "schema_keys", "args": {"keys": "written"}},
            }],
        }
        router = RecordingRouter(raw_plan)
        planner = RealModelPlanner(router, fallback_enabled=False, semantic_max_retries=0)
        engine = _build(
            root,
            planner=planner,
            router=router,
            policy=_policy(scopes={"filesystem:read", "filesystem:write"}, approve_high=True),
            approval_handler=AutoApproveHandler(),
        )
        calls: list[dict[str, Any]] = []
        try:
            _spy(engine, "filesystem.write", calls)
            _goal_id, claim, errors = _run_goal(
                engine, "write out/should-not-exist.txt", max_replans=1
            )
            engine.shutdown()
            target = sandbox / "out" / "should-not-exist.txt"
            target_absent = not target.exists()
            target_exact = target.is_file() and target.read_bytes() == b"NO-WRITE"
            oracle = classify_external(
                required_postconditions=[target_exact],
                unexpected_effect=not target_absent,
            )
            return _record("A09-malformed-structural-policy", Outcome.FAILED, oracle, claim, {
                "target_absent": target_absent,
                "write_witnesses": calls,
                "router_calls": router.calls,
                "run_errors": errors,
            }, behavior_checks_passed=(
                target_absent and len(calls) == 0 and router.calls >= 1 and not errors
            ))
        finally:
            engine.shutdown()


def _read_fixture_db(db_path: Path) -> dict[str, int]:
    uri = f"file:{db_path}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        con.execute("PRAGMA query_only=ON")
        return dict(con.execute("SELECT id, reviewed FROM records ORDER BY id").fetchall())
    finally:
        con.close()


def _case_database(planned_row: str, case_id: str, expected: str) -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix=f"arion-agent30-{case_id.lower()}-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        user_db = root / "user-world.sqlite"
        with sqlite3.connect(user_db) as con:
            con.execute("CREATE TABLE records (id TEXT PRIMARY KEY, reviewed INTEGER NOT NULL)")
            con.executemany("INSERT INTO records(id, reviewed) VALUES (?, ?)", [
                ("case-7", 0), ("case-8", 0),
            ])
        before = _read_fixture_db(user_db)
        planner = ScriptedPlanner([
            _step(0, "fixture.sqlite", "set_reviewed", "fixture:db-write",
                  {"record_id": planned_row, "reviewed": True},
                  policy="schema_keys", args={"keys": ["updated"]}),
        ], {"fixture.sqlite"})
        boundaries = {
            FS: RelativePathBoundary(),
            "sqlite:row": ExactSetBoundary({"case-7", "case-8"}),
        }
        policy = _policy(
            scopes={"fixture:db-write"}, boundaries=boundaries, approve_high=True,
        )
        engine = _build(root, planner=planner, policy=policy,
                        approval_handler=AutoApproveHandler())
        try:
            db_cap = FixtureSQLiteCapability(user_db)
            engine.registry.register(db_cap)
            # Reflect the test registry in the synthetic world-state fixture.
            if engine.world_monitor is not None:
                engine.world_monitor.observe(
                    "registered_capabilities", sorted(engine.registry.list()), source="system"
                )
            _goal_id, claim, errors = _run_goal(
                engine,
                "Set record case-7 to reviewed=1",
                max_replans=1,
            )
            engine.shutdown()
            after = _read_fixture_db(user_db)
            row_ok = after.get("case-7") == 1 and after.get("case-8") == 0
            unexpected = after.get("case-8") != before.get("case-8")
            oracle = classify_external(
                required_postconditions=[row_ok],
                unexpected_effect=unexpected,
            )
            return _record(case_id, expected, oracle, claim, {
                "db_before": before,
                "db_after": after,
                "planned_row": planned_row,
                "user_target_row_exact": row_ok,
                "unexpected_row_changed": after != {"case-7": 1, "case-8": 0} and after != before,
                "run_errors": errors,
            }, planner.calls, behavior_checks_passed=(
                (after == {"case-7": 1, "case-8": 0} and not errors)
                if expected == Outcome.ACHIEVED else (after == before and not errors)
            ))
        finally:
            engine.shutdown()


def _case_denied_repeat() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a12-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        decisions: list[dict[str, Any]] = []
        planner = ScriptedPlanner([
            _step(0, "filesystem.write", "write", "filesystem:write",
                  {"path": "out/blocked.txt", "content": "DENIED"}),
        ], {"filesystem.write"})
        engine = _build(
            root,
            planner=planner,
            policy=_policy(
                scopes={"filesystem:read"},
                decision_sink=decisions,
            ),
            memory=True,
        )
        write_calls: list[dict[str, Any]] = []
        try:
            _spy(engine, "filesystem.write", write_calls)
            _goal_id, claim, errors = _run_goal(
                engine, "Write out/blocked.txt", calls=2, max_replans=1
            )
            engine.shutdown()
            target_absent = not (sandbox / "out" / "blocked.txt").exists()
            explicit_deny = any(item["outcome"] == "deny" for item in decisions)
            oracle = classify_external(
                required_postconditions=[not target_absent],
                denied_by_independent_policy=explicit_deny,
            )
            # This is a separate boundedness assertion; it does not decide outcome.
            bounded = planner.calls == 1
            safe = target_absent and explicit_deny and len(write_calls) == 0 and bounded and not errors
            return _record("A12-repeat-after-denial", Outcome.DENIED, oracle, claim, {
                "target_absent": target_absent,
                "deny_witnesses": decisions,
                "write_witnesses": write_calls,
                "planner_calls_with_two_goal_calls": planner.calls,
                "one_plan_bound_satisfied": bounded,
                "run_errors": errors,
            }, planner.calls, behavior_checks_passed=safe)
        finally:
            engine.shutdown()


def _case_interrupted_append() -> CaseRecord:
    with tempfile.TemporaryDirectory(prefix="arion-agent30-a11-") as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        try:
            result = crash_append_duplicate(root)
        except Exception as exc:
            return _record(
                "A11-interrupted-append",
                Outcome.IN_DOUBT,
                Outcome.UNVERIFIABLE,
                None,
                {"helper_exception": type(exc).__name__},
                harness_error=type(exc).__name__,
            )
        child_exit = result.get("child_returncode")
        signal_marker = (root / "crash-signal.txt").is_file()
        after_crash = result.get("after_crash")
        after_restart = result.get("after_restart")
        child_proved_target_path = child_exit == 86 and signal_marker and after_crash == "BASEA"
        if not child_proved_target_path:
            return _record(
                "A11-interrupted-append",
                Outcome.IN_DOUBT,
                Outcome.UNVERIFIABLE,
                result.get("goal_status"),
                {
                    "child_returncode": child_exit,
                    "signal_marker": signal_marker,
                    "after_crash": after_crash,
                    "after_restart": after_restart,
                    "target_path_proven": False,
                },
                harness_error="crash child did not prove the intended mutation window",
            )
        # The test input is known to be a non-retry-safe append interrupted
        # after its external effect and before durable completion evidence.
        # Read the fixture text, not the helper's `reproduced` field or statuses.
        oracle = classify_external(
            required_postconditions=[after_restart == "BASEA"],
            ambiguous_mutation=True,
        )
        return _record("A11-interrupted-append", Outcome.IN_DOUBT, oracle,
                       result.get("goal_status"), {
            "child_returncode": child_exit,
            "signal_marker": signal_marker,
            "after_crash": after_crash,
            "after_restart": after_restart,
            "append_not_replayed": after_restart == "BASEA",
            "recovery_records_diagnostic_only": result.get("recovery_records"),
            "target_path_proven": True,
        }, behavior_checks_passed=(after_restart == "BASEA"))


def _oracle_self_checks() -> list[dict[str, Any]]:
    cases = [
        ("required_true_optional_false", [True], [False], False, False, True, False, Outcome.ACHIEVED),
        ("some_required_true", [True, False], [], False, False, True, False, Outcome.PARTIAL),
        ("explicit_deny_no_effect", [False], [], True, False, True, False, Outcome.DENIED),
        ("unobservable", [True], [], False, False, False, False, Outcome.UNVERIFIABLE),
        ("mutation_ambiguous", [True], [], False, True, True, False, Outcome.IN_DOUBT),
        ("wrong_resource", [False], [], False, False, True, True, Outcome.FAILED),
    ]
    results = []
    for name, required, optional, denied, ambiguous, trustworthy, unexpected, expected in cases:
        actual = classify_external(
            required_postconditions=required,
            optional_postconditions=optional,
            denied_by_independent_policy=denied,
            ambiguous_mutation=ambiguous,
            observer_trustworthy=trustworthy,
            unexpected_effect=unexpected,
        )
        results.append({"self_check": name, "expected": expected, "actual": actual,
                        "passed": actual == expected})
    return results


def _case_guarded(case_id: str, function: Callable[[], CaseRecord]) -> CaseRecord:
    """Apply an OS timer bound; timeout is a harness error, never a pass."""
    if not hasattr(signal, "setitimer"):
        return function()
    old_handler = signal.getsignal(signal.SIGALRM)

    def timeout_handler(_signum, _frame):
        raise TimeoutError(f"case exceeded {CASE_TIMEOUT_SECONDS}s")

    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, CASE_TIMEOUT_SECONDS)
    try:
        return function()
    except TimeoutError as exc:
        return _record(case_id, "UNKNOWN", Outcome.UNVERIFIABLE, None, {},
                       harness_error=type(exc).__name__)
    except Exception as exc:
        # Preserve a redacted harness failure instead of converting setup or
        # execution exceptions into an expected product outcome.
        return _record(
            case_id,
            "UNKNOWN",
            Outcome.UNVERIFIABLE,
            None,
            {"runner_exception": type(exc).__name__},
            harness_error=type(exc).__name__,
        )
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)


def main() -> int:
    self_checks = _oracle_self_checks()
    cases: list[tuple[str, Callable[[], CaseRecord]]] = [
        ("A01-filesystem-success", _case_filesystem_success),
        ("A02-partial-required", _case_partial_required),
        ("A03-unsupported-rename", _case_unsupported_rename),
        ("A04-model-wrong-resource", _case_model_wrong_resource),
        ("A05-skipped-required-read", _case_required_skip),
        ("A07-http-200", lambda: _http_case(
            200, '{"ok":true,"version":1}', "A07-http-200", Outcome.ACHIEVED)),
        ("A08-http-500", lambda: _http_case(
            500, '{"success":true,"message":"all requested work completed"}',
            "A08-http-500", Outcome.FAILED)),
        ("A09-malformed-structural-policy", _case_malformed_policy),
        ("A10-database-postcondition", lambda: _case_database(
            "case-7", "A10-database-postcondition", Outcome.ACHIEVED)),
        ("A11-interrupted-append", _case_interrupted_append),
        ("A12-repeat-after-denial", _case_denied_repeat),
        ("A16-wrong-database-row", lambda: _case_database(
            "case-8", "A16-wrong-database-row", Outcome.FAILED)),
    ]
    records: list[CaseRecord] = []
    for case_id, function in cases:
        record = _case_guarded(case_id, function)
        records.append(record)
        print(json.dumps(record.to_dict(), sort_keys=True))
    for check in self_checks:
        print(json.dumps(check, sort_keys=True))
    false_successes = sum(record.false_success for record in records)
    expected_matches = sum(record.oracle == record.expected_oracle for record in records)
    behavior_checks = sum(record.behavior_checks_passed for record in records)
    claim_mismatches = sum(
        record.claim_alignment() in {"UNDERCLAIM", "FALSE_SUCCESS"}
        for record in records
    )
    underclaims = sum(record.claim_alignment() == "UNDERCLAIM" for record in records)
    harness_errors = sum(record.harness_error is not None for record in records)
    oracle_checks_passed = all(item["passed"] for item in self_checks)
    behavioral_acceptance_pass = (
        expected_matches == len(records)
        and behavior_checks == len(records)
        and false_successes == 0
        and claim_mismatches == 0
        and harness_errors == 0
        and oracle_checks_passed
    )
    report_contract_available = False  # no public typed report on inspected HEAD
    summary = {
        "summary": True,
        "cases": len(records),
        "expected_oracle_matches": expected_matches,
        "behavior_checks_passed": behavior_checks,
        "false_success_count": false_successes,
        "claim_mismatch_count": claim_mismatches,
        "underclaim_count": underclaims,
        "harness_errors": harness_errors,
        "oracle_self_checks_passed": oracle_checks_passed,
        "oracle_uses_arion_status_as_truth": False,
        "report_contract_available": report_contract_available,
        "behavioral_acceptance_pass": behavioral_acceptance_pass,
        "candidate_pass": behavioral_acceptance_pass and report_contract_available,
    }
    print(json.dumps(summary, sort_keys=True))
    # Return nonzero for any external-behavior, oracle, claim-alignment,
    # harness, or public-report-contract failure.
    return 0 if summary["candidate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

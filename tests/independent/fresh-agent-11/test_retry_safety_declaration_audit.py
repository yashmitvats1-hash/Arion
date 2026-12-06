"""Fresh-11 retry-safety and capability-catalog declaration audit (test-only).

Baseline / interim / non-canonical: measured against main @ 77dad38.
These tests encode the REQUIRED safe behavior per Issue #45 D-12
("Unknown means unknown"). On the baseline, defect-reproduction tests
FAIL — that failure IS the audit evidence. Positive controls PASS.
No production code is modified by this file.
"""
from __future__ import annotations
import sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
import arion
assert str(REPO) in arion.__file__, f"foreign tree: {arion.__file__}"

from arion.bootstrap import build_engine
from arion.capabilities.registry import (
    ActionSpec, CapabilityRegistry, is_mutating,
)
from arion.orchestration.authz import AuthorizationRequest, Actor
from arion.intelligence.plan_schema import FORBIDDEN_STEP_FIELDS


def _engine():
    td = tempfile.mkdtemp()
    return build_engine(db_path=Path(td) / "t.db", sandbox_root=REPO)


class FakeCap:
    name = "fake.cap"
    description = "fake"
    def __init__(self, spec): self.actions = [spec]
    def execute(self, action, params): return {}


def test_shipped_catalog_all_explicit_and_valid():
    """Positive control: every shipped ActionSpec declares bool retry fields."""
    eng = _engine()
    reg = eng.registry
    assert sorted(reg.list()) == [
        "filesystem.append", "filesystem.read", "filesystem.search",
        "filesystem.write", "git.log", "http.get",
    ]
    count = 0
    for cap_name in reg.list():
        for spec in reg.get(cap_name).actions:
            count += 1
            assert isinstance(spec.retry_safe, bool), f"{cap_name}.{spec.name} retry_safe={spec.retry_safe!r}"
            assert isinstance(spec.idempotent, bool), f"{cap_name}.{spec.name} idempotent={spec.idempotent!r}"
            assert isinstance(spec.reversible, bool), f"{cap_name}.{spec.name} reversible={spec.reversible!r}"
            assert spec.side_effects in ("none", "read_only", "mutating", "irreversible"), spec.side_effects
            assert spec.risk in ("none", "low", "medium", "high"), spec.risk
    assert count == 8


def test_minimal_actionspec_defaults_are_fail_closed():
    """REQUIRED: omitted retry fields must be UNKNOWN/unsafe, not True."""
    spec = ActionSpec(name="x", description="x", required_scope="s:read")
    assert spec.retry_safe is False, f"omitted retry_safe defaults to {spec.retry_safe!r} (permissive)"
    assert spec.idempotent is False
    assert spec.reversible is False


def test_string_retry_safe_false_is_refused():
    """REQUIRED: retry_safe='false' (string) must be refused at registration."""
    spec = ActionSpec(name="a", description="a", required_scope="s", retry_safe="false")
    reg = CapabilityRegistry()
    try:
        reg.register(FakeCap(spec))
    except Exception:
        return  # refused = safe
    assert False, "retry_safe='false' registered; engine truthiness retries (bool('false')==True)"


def test_none_retry_safe_is_refused():
    """REQUIRED: retry_safe=None must be refused, not silently registered."""
    spec = ActionSpec(name="a", description="a", required_scope="s", retry_safe=None)
    reg = CapabilityRegistry()
    try:
        reg.register(FakeCap(spec))
    except Exception:
        return
    assert False, "retry_safe=None registered"


def test_case_mismatched_side_effects_is_refused():
    """REQUIRED: side_effects='Mutating' must be refused (is_mutating is case-sensitive)."""
    spec = ActionSpec(name="a", description="a", required_scope="s", side_effects="Mutating")
    reg = CapabilityRegistry()
    try:
        reg.register(FakeCap(spec))
    except Exception:
        return
    assert False, f"side_effects='Mutating' registered; is_mutating={is_mutating(spec)} (no lock/recovery)"


def test_authz_fingerprint_sensitive_to_retry_safe():
    """REQUIRED: approval fingerprint must change when retry_safe changes."""
    eng = _engine()
    spec = eng.registry.action_spec("filesystem.read", "read")
    def req():
        return AuthorizationRequest(actor=Actor.user("u"), task_id="t", step_index=0,
            capability="filesystem.read", action="read", scope=spec.required_scope,
            params={"path": "README.md"}, resource="README.md", resource_kind="filesystem:path",
            risk=spec.risk, side_effects=spec.side_effects,
            idempotent=spec.idempotent, retry_safe=spec.retry_safe)
    base = eng._authz_fingerprint(req())
    orig = spec.retry_safe
    spec.retry_safe = False
    try:
        changed = eng._authz_fingerprint(req())
    finally:
        spec.retry_safe = orig
    assert changed != base, "fingerprint identical after retry_safe True->False (approval survives declaration change)"


def test_authz_fingerprint_sensitive_to_side_effects():
    """Positive control: fingerprint DOES change on side_effects change."""
    eng = _engine()
    spec = eng.registry.action_spec("filesystem.read", "read")
    def req():
        return AuthorizationRequest(actor=Actor.user("u"), task_id="t", step_index=0,
            capability="filesystem.read", action="read", scope=spec.required_scope,
            params={"path": "README.md"}, resource="README.md", resource_kind="filesystem:path",
            risk=spec.risk, side_effects=spec.side_effects,
            idempotent=spec.idempotent, retry_safe=spec.retry_safe)
    base = eng._authz_fingerprint(req())
    orig = spec.side_effects
    spec.side_effects = "mutating"
    try:
        changed = eng._authz_fingerprint(req())
    finally:
        spec.side_effects = orig
    assert changed != base


def test_capabilities_summary_exposes_retry_fields():
    """Positive control: model planner catalog includes retry declarations."""
    eng = _engine()
    summ = eng.registry.capabilities_summary()
    for cap in summ:
        for a in cap["actions"]:
            assert "retry_safe" in a and "idempotent" in a and "side_effects" in a


def test_plan_schema_forbids_model_setting_retry_fields():
    """Positive control: model cannot set retry fields via PlanSchema."""
    for f in ("retry_safe", "idempotent", "side_effects", "reversible"):
        assert f in FORBIDDEN_STEP_FIELDS


def test_planstep_max_attempts_bounded():
    """Positive control: retry loop is bounded by max_attempts (default 2)."""
    from arion.state.models import PlanStep
    s = PlanStep(index=0, intent="i", capability="c", action="a", scope="s")
    assert s.max_attempts == 2
    assert s.attempts == 0

"""Fresh-11 retry-safety and capability-catalog declaration audit (read-only).

Baseline / interim / non-canonical: measured against main @ 77dad38.
No production code is modified. Run: python3 docs/coordination/agent-evidence/fresh-agent-11/audit_retry_safety.py
"""
from __future__ import annotations
import sys, tempfile
from pathlib import Path

# Ensure the audited tree is the repo checkout, not an installed copy.
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
import arion
print(f"arion.__file__ = {arion.__file__}")
assert str(REPO) in arion.__file__, f"foreign tree: {arion.__file__} not under {REPO}"

from arion.bootstrap import build_engine
from arion.capabilities.registry import (
    ActionSpec, CapabilityRegistry, is_mutating, validate_capability_declaration,
    CapabilityDeclarationError,
)
from arion.orchestration.authz import AuthorizationRequest, Actor

print("\n=== A. Registered ActionSpec inventory (bootstrap, main @77dad38) ===")
with tempfile.TemporaryDirectory() as td:
    eng = build_engine(db_path=Path(td)/"t.db", sandbox_root=REPO)
    reg = eng.registry
    for cap_name in reg.list():
        cap = reg.get(cap_name)
        for spec in cap.actions:
            print(f"{cap_name}.{spec.name}: scope={spec.required_scope!r} risk={spec.risk!r} "
                  f"side_effects={spec.side_effects!r} reversible={spec.reversible!r} "
                  f"idempotent={spec.idempotent!r} retry_safe={spec.retry_safe!r} "
                  f"resource={spec.resource_kind!r}/{spec.resource_param!r} "
                  f"verif={spec.default_verification!r} srp={spec.security_relevant_params!r} "
                  f"is_mutating={is_mutating(spec)}")
    # Check for omitted fields: all shipped specs declare all four execution fields explicitly.
    print("\n--- omitted-field check: construct minimal ActionSpec ---")
    minimal = ActionSpec(name="x", description="x", required_scope="s:read")
    print(f"minimal defaults: retry_safe={minimal.retry_safe!r} idempotent={minimal.idempotent!r} "
          f"reversible={minimal.reversible!r} side_effects={minimal.side_effects!r} risk={minimal.risk!r}")
    print("NOTE: defaults are permissive (True/read_only/low). Omitted == declared-safe.")

print("\n=== B. Registration validation: malformed retry fields accepted? ===")
class FakeCap:
    name = "fake.cap"
    description = "fake"
    def __init__(self, spec): self.actions = [spec]
    def execute(self, action, params): return {}

def try_register(label, spec):
    reg2 = CapabilityRegistry()
    try:
        reg2.register(FakeCap(spec))
        print(f"{label}: REGISTERED (no error) -> retry_safe={spec.retry_safe!r} side_effects={spec.side_effects!r} is_mutating={is_mutating(spec)}")
    except CapabilityDeclarationError as e:
        print(f"{label}: REFUSED: {e}")

try_register("retry_safe='yes' (string)", ActionSpec(name="a", description="a", required_scope="s", retry_safe="yes"))
try_register("retry_safe='false' (string)", ActionSpec(name="a", description="a", required_scope="s", retry_safe="false"))
try_register("retry_safe=None", ActionSpec(name="a", description="a", required_scope="s", retry_safe=None))
try_register("retry_safe=1 (int)", ActionSpec(name="a", description="a", required_scope="s", retry_safe=1))
try_register("side_effects='Mutating' (case)", ActionSpec(name="a", description="a", required_scope="s", side_effects="Mutating"))
try_register("side_effects='mutating ' (trailing space)", ActionSpec(name="a", description="a", required_scope="s", side_effects="mutating "))
try_register("side_effects=None", ActionSpec(name="a", description="a", required_scope="s", side_effects=None))
try_register("idempotent='yes' (string)", ActionSpec(name="a", description="a", required_scope="s", idempotent="yes"))
try_register("risk='critical' (unknown)", ActionSpec(name="a", description="a", required_scope="s", risk="critical"))

print("\n=== C. Engine truthiness: what does `if not spec.retry_safe` do? ===")
for v in [True, False, None, "yes", "false", "", 0, 1]:
    print(f"retry_safe={v!r:8} -> bool={bool(v)!s:5} -> engine retries={bool(v)}")

print("\n=== D. Authz fingerprint sensitivity to retry-field changes ===")
with tempfile.TemporaryDirectory() as td:
    eng = build_engine(db_path=Path(td)/"t.db", sandbox_root=REPO)
    reg = eng.registry
    spec = reg.action_spec("filesystem.read", "read")
    def req():
        return AuthorizationRequest(actor=Actor.user("u"), task_id="t", step_index=0,
            capability="filesystem.read", action="read", scope=spec.required_scope,
            params={"path": "README.md"}, resource="README.md", resource_kind="filesystem:path",
            risk=spec.risk, side_effects=spec.side_effects, idempotent=spec.idempotent, retry_safe=spec.retry_safe)
    base = eng._authz_fingerprint(req())
    print(f"base fingerprint keys: {sorted(base.keys())}")
    print(f"base: {base}")
    # Mutate live spec retry_safe and recompute (simulates declaration change after approval)
    orig = spec.retry_safe
    spec.retry_safe = False
    try:
        changed = eng._authz_fingerprint(req())
        print(f"after retry_safe True->False: identical={changed == base} -> {changed}")
    finally:
        spec.retry_safe = orig
    orig2 = spec.side_effects
    spec.side_effects = "mutating"
    try:
        changed2 = eng._authz_fingerprint(req())
        print(f"after side_effects read_only->mutating: identical={changed2 == base}")
    finally:
        spec.side_effects = orig2

print("\n=== E. capabilities_summary includes retry fields? ===")
with tempfile.TemporaryDirectory() as td:
    eng = build_engine(db_path=Path(td)/"t.db", sandbox_root=REPO)
    summ = eng.registry.capabilities_summary()
    a0 = summ[0]["actions"][0]
    print(f"summary action keys: {sorted(a0.keys())}")
    print(f"retry_safe in summary: {'retry_safe' in a0}, value={a0.get('retry_safe')!r}")
    print(f"default_verification in summary: {a0.get('default_verification')!r}")

print("\n=== F. AuthorizationRequest defaults ===")
r = AuthorizationRequest(actor=Actor.user("u"), task_id="t", step_index=0, capability="c", action="a", scope="s", params={})
print(f"hand-built request defaults: retry_safe={r.retry_safe!r} idempotent={r.idempotent!r} risk={r.risk!r} side_effects={r.side_effects!r}")

print("\nAUDIT DONE (baseline/non-canonical). No production code modified.")

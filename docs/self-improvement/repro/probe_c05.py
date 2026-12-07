"""Agent 9 probe: C05 / FS-02 — does an EXECUTION failure mint a permission-denial belief?
Real classes only; runs against a disposable archive copy (PYTHONPATH). No repo writes.
"""
import sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
if root == Path("/home/user/Arion").resolve():
    raise SystemExit("REFUSED: run against a git-archive copy, never the live checkout")
import arion
assert Path(arion.__file__).resolve().is_relative_to(root), ("IMPORT NOT FROM COPY", arion.__file__)
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.guidance import build_guidance_for_episode
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.state.models import new_id

def episode(outcome, status, failures, authorization):
    return Episode(
        episode_id=new_id("ep"), task_id=new_id("task"), goal_id="goal-1",
        goal="read notes.txt", outcome=outcome,
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": status, "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read", "status": status, "attempts": 1}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read", "resource": "notes.txt"}],
        verification={}, failures=failures, authorization=authorization,
        tags=["filesystem.read", outcome], importance=0.5,
    )

AUTH_PATTERNS = ("not permitted", "requires authorization", "does not grant", "not granted")

def run(label, ep):
    ref = DeterministicReflector().reflect(ep)
    g = build_guidance_for_episode(ep, ref)
    beliefs = DeterministicBeliefDeriver().derive([ep], [ref], [g] if g else [])
    # Match on MEANING, not one wording: any belief asserting an authorization/policy denial.
    # (Round-6 fix: the candidate reworded the real-denial belief to "requires authorization the
    # current policy does not grant", which the old "not permitted" string missed.)
    stmts = [b.statement for b in beliefs if any(k in b.statement.lower() for k in AUTH_PATTERNS)]
    print(f"{label}:GUIDANCE={None if g is None else (g.category, g.strategy, g.reason[:90])}")
    print(f"{label}:ALL_BELIEFS={[b.statement[:100] for b in beliefs]}")
    print(f"{label}:DENIAL_BELIEFS={stmts}")
    return g, stmts

# CASE1: genuine execution failure (FileNotFoundError), no authorization denial anywhere
case1 = episode("failed", "failed",
                [{"step": 0, "capability": "filesystem.read", "action": "read",
                  "error": "FileNotFoundError: notes.txt", "category": "execution"}],
                {})
g1, s1 = run("CASE1_EXEC_FAILURE", case1)
# CASE2 (positive control): genuine authorization denial recorded by the engine
case2 = episode("denied", "denied", [],
                {"denials": [{"step": 0, "capability": "filesystem.read", "action": "read",
                              "resource": "notes.txt", "reason": "scope 'filesystem:read' not permitted by policy"}]})
g2, s2 = run("CASE2_REAL_DENIAL_CONTROL", case2)
print(f"C05_BUG_PRESENT={bool(s1)}")
print(f"CONTROL_DENIAL_BELIEF_PRESENT={bool(s2)}")

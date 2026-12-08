"""Agent 9 — S1-A reachability harness (Issue #92 §10 task 4).

Read-only probe. Writes nothing into the repository: every DB and sandbox is a
disposable tmp dir. It answers ONE question per registered action:

    can this action be executed through (A) the default CLI planner,
    (B) the model planner path, or (C) only through programmatic API?

Path A is measured by the CLI transcripts in s1a-evidence-cli-transcripts.md
(and re-stated here for completeness). Path B uses RealModelPlanner with a
scripted router returning a plan that names the action, in STRICT mode
(fallback_enabled=False) so a rejection is distinguishable from a fallback.
Path C builds the real engine via bootstrap.build_engine with an explicitly
permissive policy (the only way to authorize more than the default scopes) and
executes the same step, then checks an EXTERNAL oracle (filesystem state,
transport call log) rather than Arion's own reported status.

Run:  python3 s1a-harness-reachability.py
Source SHA inspected: 77dad38ed05e4992a471f86c205a626e96ab81a0
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpResponse, UrlBoundary
from arion.capabilities.registry import CapabilityRegistry
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.write import FilesystemWriteCapability
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.search import FilesystemSearchCapability
from arion.capabilities.git import GitLogCapability
from arion.capabilities.http import HttpGetCapability
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.orchestration.authz import (
    AutoApproveHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, VerificationPolicy

SANDBOX_FILES = {
    "notes.txt": "alpha\nbravo\ncharlie\n",
    "README.md": "# fixture\n",
    "sub/nested.txt": "nested\n",
}


def make_sandbox(git: bool = False) -> Path:
    root = Path(tempfile.mkdtemp(prefix="a9sb_"))
    for rel, content in SANDBOX_FILES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    if git:
        import subprocess
        env = {"GIT_AUTHOR_NAME": "a9", "GIT_AUTHOR_EMAIL": "a9@example.invalid",
               "GIT_COMMITTER_NAME": "a9", "GIT_COMMITTER_EMAIL": "a9@example.invalid",
               "PATH": "/usr/bin:/bin"}
        subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, env=env, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "fixture"], cwd=root, env=env, check=True)
    return root


SCOPES = {
    "filesystem.read": "filesystem:read",
    "filesystem.search": "filesystem:read",
    "filesystem.write": "filesystem:write",
    "filesystem.append": "filesystem:write",
    "git.log": "git:read",
    "http.get": "http:get",
}

# Model payloads may only declare the two read-only policies (PlanSchema law).
# The expected keys mirror what the deterministic planner declares for the same
# action, so a verification failure here means the RESULT lacks the key.
KEYS = {
    ("filesystem.read", "read"): ["content"],
    ("git.log", "log"): ["commits"],
    ("http.get", "get"): ["status", "body"],
}


def verify_payload(capability: str, action: str, policy: str) -> dict:
    if policy != "schema_keys":
        return {"policy": policy, "args": {}}
    return {"policy": "schema_keys", "args": {"keys": KEYS.get((capability, action), ["content"])}}


def step(capability: str, action: str, params: dict, policy: str) -> PlanStep:
    args = verify_payload(capability, action, policy)["args"]
    return PlanStep(
        index=0,
        intent=f"{capability}/{action}",
        capability=capability,
        action=action,
        scope=SCOPES[capability],
        params=params,
        verification=VerificationPolicy(policy, args),
    )


class StaticPlanner:
    """Planner that emits exactly one pre-built step (programmatic API path)."""

    def __init__(self, plan_step: PlanStep):
        self._step = plan_step
        self.last_source = "static"

    def plan(self, goal_description, task_id, registry, context=None):
        return [self._step]

    def required_capabilities(self, goal_description):
        return {self._step.capability}


class FakeRouter:
    """Scripted ModelRouter: returns one structured plan naming one action."""

    def __init__(self, capability: str, action: str, params: dict, policy: str):
        self.payload = {
            "version": PLAN_SCHEMA_VERSION,
            "intent": f"probe {capability}/{action}",
            "steps": [{
                "intent": f"probe {capability}/{action}",
                "capability": capability,
                "action": action,
                "params": params,
                "verification": verify_payload(capability, action, policy),
            }],
        }
        self.calls = 0

    def generate(self, prompt, **kwargs):
        return "scripted"

    def plan_structured(self, goal, capabilities, context):
        self.calls += 1
        return PlanSchema.from_dict(self.payload)


def registry_for(sandbox: Path) -> CapabilityRegistry:
    reg = CapabilityRegistry()
    reg.register(FilesystemReadCapability(sandbox))
    reg.register(FilesystemWriteCapability(sandbox))
    reg.register(FilesystemAppendCapability(sandbox))
    reg.register(FilesystemSearchCapability(sandbox))
    reg.register(GitLogCapability(sandbox))
    reg.register(HttpGetCapability(transport=FakeTransport(
        {"https://example.com/": HttpResponse(status=200, body="probe-body", headers={})}
    )))
    return reg


# capability, action, params, verification policy, CLI-planner reachable?
# (capability, action, params, execution-policy, model-payload-policy, CLI reachability)
CASES = [
    ("filesystem.read", "read", {"path": "notes.txt"}, "schema_keys", "schema_keys",
     "YES (default planner)"),
    ("filesystem.read", "list", {"path": "."}, "non_empty", "non_empty",
     "YES (default planner)"),
    ("filesystem.search", "search", {"pattern": "*.txt", "directory": ".", "max_results": 10},
     "non_empty", "non_empty", "NO (planner never emits)"),
    ("filesystem.write", "write", {"path": "out.txt", "content": "hello", "overwrite": False},
     "write_verified", "non_empty", "NO (planner never emits + scope denied)"),
    ("filesystem.append", "append", {"path": "notes.txt", "content": "delta\n"},
     "append_verified", "non_empty", "NO (planner never emits + scope denied)"),
    ("git.log", "log", {"repo": ".", "limit": 3}, "schema_keys", "non_empty",
     "YES (default planner)"),
    ("git.log", "branches", {"repo": "."}, "non_empty", "non_empty",
     "YES (default planner)"),
    ("http.get", "get", {"url": "https://example.com/"}, "schema_keys", "schema_keys",
     "NO (denied: no url boundary)"),
]

PERMISSIVE = ResourcePolicy(
    allowed_scopes={"filesystem:read", "filesystem:write", "git:read", "http:get"},
    risk_deny=set(),
    risk_approve=set(),
    boundaries={"filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary({"https://example.com"})},
)

PENDING_HIGH = ResourcePolicy(
    allowed_scopes={"filesystem:read", "filesystem:write", "git:read", "http:get"},
    risk_deny=set(),
    risk_approve={"high"},
    boundaries={"filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary({"https://example.com"})},
)


def run_case(capability, action, params, policy_name, model_policy, cli_reach):
    """Returns a dict describing B (model planner) and C (programmatic engine)."""
    out = {"capability": capability, "action": action, "cli_planner": cli_reach}

    # ---- Path B: model planner acceptance (strict mode: no fallback) -------
    sb = make_sandbox(git=capability == "git.log")
    try:
        router = FakeRouter(capability, action, params, model_policy)
        planner = RealModelPlanner(router, events=None, fallback_enabled=False)
        try:
            steps = planner.plan("probe goal", "task_probe", registry_for(sb))
            out["model_planner"] = (
                f"ACCEPTED ({len(steps)} step: {steps[0].capability}/{steps[0].action}, "
                f"scope={steps[0].scope}, verification={steps[0].verification.policy})"
            )
        except Exception as exc:  # noqa: BLE001 - probe reports the type
            out["model_planner"] = f"REJECTED ({type(exc).__name__}: {str(exc)[:140]})"
    finally:
        shutil.rmtree(sb, ignore_errors=True)

    # ---- Path C: programmatic engine execution ----------------------------
    sb = make_sandbox(git=capability == "git.log")
    db = Path(tempfile.mkdtemp(prefix="a9db_")) / "p.db"
    engine = None
    try:
        engine = build_engine(
            db_path=db, sandbox_root=sb, jsonl_log=None,
            policy=PERMISSIVE, approval_handler=AutoApproveHandler(),
            planner=StaticPlanner(step(capability, action, params, policy_name)),
            memory=True, cognition=True, scheduler_reclaim_on_start=False,
        )
        goal = engine.submit_goal(f"probe {capability}/{action}")
        goal = engine.run_goal(goal.id)
        tasks = [t for t in engine.storage.list_tasks() if t.goal_id == goal.id]
        task = tasks[-1] if tasks else None
        out["engine_status"] = f"goal={goal.status_value} task={task.status.value if task else '-'}"
        if task is not None:
            err = (task.error or "")[:120]
            if err:
                out["engine_status"] += f" error={err}"
        # external oracles (never Arion's own status)
        oracles = {}
        if capability.startswith("filesystem") and action in ("write", "append"):
            target = sb / params["path"]
            oracles["path_exists"] = target.exists()
            oracles["size"] = target.stat().st_size if target.exists() else None
            if target.exists():
                oracles["content_len"] = len(target.read_text(encoding="utf-8"))
        elif action == "search":
            oracles["matching_files_on_disk"] = sorted(
                str(p.relative_to(sb)) for p in sb.rglob("*.txt")
            )
        elif capability == "git.log":
            oracles["is_git_repo"] = (sb / ".git").exists()
        out["oracle"] = json.dumps(oracles, sort_keys=True)
    except Exception as exc:  # noqa: BLE001
        out["engine_status"] = f"EXCEPTION {type(exc).__name__}: {str(exc)[:160]}"
        out["oracle"] = "{}"
    finally:
        if engine is not None:
            try:
                engine.shutdown()
            except Exception:  # noqa: BLE001
                pass
        shutil.rmtree(sb, ignore_errors=True)
        shutil.rmtree(db.parent, ignore_errors=True)
    return out


def approval_gate_probe():
    """Write under risk_approve={'high'} + PendingApprovalHandler: must NOT mutate."""
    sb = make_sandbox()
    db = Path(tempfile.mkdtemp(prefix="a9db_")) / "g.db"
    engine = None
    result = {}
    try:
        engine = build_engine(
            db_path=db, sandbox_root=sb, jsonl_log=None,
            policy=PENDING_HIGH, approval_handler=PendingApprovalHandler(),
            planner=StaticPlanner(step("filesystem.write", "write",
                                       {"path": "gated.txt", "content": "x", "overwrite": False},
                                       "write_verified")),
            memory=True, cognition=True, scheduler_reclaim_on_start=False,
        )
        goal = engine.submit_goal("probe gated write")
        goal = engine.run_goal(goal.id)
        tasks = [t for t in engine.storage.list_tasks() if t.goal_id == goal.id]
        task = tasks[-1] if tasks else None
        result["goal_status"] = goal.status_value
        result["task_status"] = task.status.value if task else None
        result["file_created_before_approval"] = (sb / "gated.txt").exists()
        if task is not None and task.status.value == "awaiting_approval":
            from arion.orchestration.authz import ApprovalOutcome
            req = engine.approval_store.list_requests()[0]
            engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED)
            goal = engine.run_goal(goal.id)
            result["goal_status_after_approval"] = goal.status_value
            result["file_created_after_approval"] = (sb / "gated.txt").exists()
            result["file_content"] = (
                (sb / "gated.txt").read_text(encoding="utf-8")
                if (sb / "gated.txt").exists() else None
            )
    finally:
        if engine is not None:
            try:
                engine.shutdown()
            except Exception:  # noqa: BLE001
                pass
        shutil.rmtree(sb, ignore_errors=True)
        shutil.rmtree(db.parent, ignore_errors=True)
    return result


if __name__ == "__main__":
    print(f"source_sha_probe_start={__import__('subprocess').run(['git','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()}")
    for case in CASES:
        row = run_case(*case)
        print("\n---")
        for k, v in row.items():
            print(f"{k}: {v}")
    print("\n=== approval gate probe (write, risk_approve=high, PendingApprovalHandler) ===")
    for k, v in approval_gate_probe().items():
        print(f"{k}: {v}")

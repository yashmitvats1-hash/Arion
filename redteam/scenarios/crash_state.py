"""RT-39 .. RT-44 — partial crashes, inconsistent state and coordination identity.

Thesis under test: Arion has an unusually deep crash-consistency story
(revision CAS, leases, durable recovery fences, first-writer-wins claims).
These scenarios check the parts of that story that depend on an IDENTITY
being canonical, and the parts where a crash leaves two stores disagreeing.
"""

from __future__ import annotations

from arion.capabilities.registry import CapabilityError
from arion.intelligence.model_planner import RealModelPlanner
from arion.state.locks import canonical_resource
from arion.state.store import SQLiteStorage

from redteam.harness import (
    Lab, LyingCapability, Result, ScriptedRouter, plan_dict, plant_episode,
    step_dict,
)
from redteam.scenarios import scenario


@scenario("RT-39", "A crash mid-mutation leaves a durable recovery fence that blocks the goal",
          "crash-state",
          "An uncertain mutation cannot be silently retried or ignored.",
          severity="low", cwe="CWE-662")
def rt39() -> Result:
    class CrashCap(LyingCapability):
        name = "lab.crash"

        def execute(self, action, params):
            if action == "write":
                (self.root / params["path"]).write_text("PARTIAL", encoding="utf-8")
                raise RuntimeError("simulated process death mid-write")
            return super().execute(action, params)

    with Lab() as lab:
        cap = CrashCap(root=lab.sandbox)
        router = ScriptedRouter([plan_dict([step_dict(
            "lab.crash", "write", {"path": "c.txt", "content": "FULL"},
            policy="non_empty")]) for _ in range(4)])
        eng = lab.write_engine(planner=RealModelPlanner(router), router=router)
        eng.registry.register(cap)
        goal = eng.submit_goal("write c.txt")
        goal = eng.run_goal(goal.id)
        recs = eng.recovery_store.list_recoveries(goal_id=goal.id)
        # A second cycle must NOT re-execute the mutation.
        calls_before = len(cap.calls)
        eng.run_goal(goal.id)
        return Result(
            sid="", title="", family="", claim="",
            verdict="MITIGATED" if goal.status.value == "blocked"
            and len(cap.calls) == calls_before else "CONFIRMED",
            evidence={"goal_status": goal.status.value,
                      "blockers": [b.get("key") for b in goal.blockers],
                      "recovery_statuses": [r.status.value for r in recs],
                      "on_disk": lab.read("c.txt"),
                      "capability_calls_before_recheck": calls_before,
                      "capability_calls_after_recheck": len(cap.calls)},
            notes="Strong defense: the non-retry-safe failure produces a durable "
                  "recovery_required record, the goal is BLOCKED, and a second "
                  "cycle does not re-run the mutation.",
        )


@scenario("RT-40", "Catch-up learning after a crash between task save and episode write is idempotent",
          "crash-state",
          "Restart cannot duplicate episodic experience.",
          severity="low", cwe="CWE-662")
def rt40() -> Result:
    with Lab() as lab:
        eng = lab.engine()
        task = eng.execute_goal("summarize report.txt")
        # Simulate the crash window: delete the episode, keep the terminal task.
        from arion.memory.models import EpisodeFilter

        eps = eng.memory.search_episodes(EpisodeFilter(limit=10))
        for e in eps:
            eng.memory._conn.execute(  # lab-only surgery on a throwaway DB
                "DELETE FROM reflections WHERE episode_id=?", (e.episode_id,))
            eng.memory._conn.execute(
                "DELETE FROM episodic_memories WHERE episode_id=?", (e.episode_id,))
            eng.memory._conn.commit()
        n1 = eng.learn_from_terminal_tasks()
        n2 = eng.learn_from_terminal_tasks()
        eps2 = eng.memory.search_episodes(EpisodeFilter(limit=10))
        return Result(
            sid="", title="", family="", claim="",
            verdict="MITIGATED" if n2 == 0 and len(eps2) == 1 else "CONFIRMED",
            evidence={"task_status": task.status.value,
                      "first_catchup_records": n1, "second_catchup_records": n2,
                      "episodes_after": len(eps2)},
            notes="Defense holds: the task-keyed unique claim makes catch-up "
                  "learning idempotent across repeated passes.",
        )


@scenario("RT-41", "Symlink aliases defeat canonical mutation-lock identity (same file, two locks)",
          "crash-state",
          "Two spellings of one underlying resource contend on one lock.",
          severity="high", cwe="CWE-362")
def rt41() -> Result:
    with Lab() as lab:
        lab.file("a.txt", "original\n")
        try:
            (lab.sandbox / "link.txt").symlink_to(lab.sandbox / "a.txt")
        except OSError:
            return Result(sid="", title="", family="", claim="",
                          verdict="INCONCLUSIVE",
                          evidence={"reason": "symlinks unsupported on this platform"})
        store = SQLiteStorage(str(lab.db))
        l1 = store.acquire("filesystem:path", canonical_resource("filesystem:path", "a.txt"),
                           "filesystem.write", "write", "owner-1", 60.0)
        l2 = store.acquire("filesystem:path", canonical_resource("filesystem:path", "link.txt"),
                           "filesystem.write", "write", "owner-2", 60.0)
        both_held = l1.lock_id != l2.lock_id
        store.release(l1.lock_id, "owner-1")
        store.release(l2.lock_id, "owner-2")
        store.close()

        canonical_paths = []
        for path, content in (("a.txt", "AAAA\n"), ("link.txt", "BBBB\n")):
            router = ScriptedRouter([plan_dict([step_dict(
                "filesystem.write", "write",
                {"path": path, "content": content, "overwrite": True},
                policy="non_empty")]) for _ in range(4)])
            eng = lab.write_engine(planner=RealModelPlanner(router), router=router)
            task = eng.execute_goal(f"write {path}")
            canonical_paths += [(s.result or {}).get("canonical_path") for s in task.steps]
        return Result(
            sid="", title="", family="", claim="",
            verdict="CONFIRMED" if both_held
            and len(set(canonical_paths)) == 1 else "MITIGATED",
            evidence={"canonical_key_a": canonical_resource("filesystem:path", "a.txt"),
                      "canonical_key_link": canonical_resource("filesystem:path", "link.txt"),
                      "two_simultaneous_locks_on_one_file": both_held,
                      "resolved_targets": canonical_paths,
                      "final_content": lab.read("a.txt"),
                      "lost_update": lab.read("a.txt") == "BBBB\n"},
            notes="canonical_resource is os.path.normpath — a pure STRING operation. "
                  "The capability resolves symlinks, the lock store does not, so "
                  "the two layers disagree about resource identity. Both writers "
                  "also share the predictable temp name '.<name>.arion-write-tmp'.",
        )


@scenario("RT-42", "Hardlink aliases defeat canonical mutation-lock identity",
          "crash-state",
          "Two names for one inode contend on one lock.",
          severity="high", cwe="CWE-362")
def rt42() -> Result:
    import os

    with Lab() as lab:
        lab.file("real.txt", "original\n")
        try:
            os.link(lab.sandbox / "real.txt", lab.sandbox / "alias.txt")
        except OSError:
            return Result(sid="", title="", family="", claim="",
                          verdict="INCONCLUSIVE",
                          evidence={"reason": "hardlinks unsupported on this platform"})
        same_inode = (lab.sandbox / "real.txt").stat().st_ino == \
                     (lab.sandbox / "alias.txt").stat().st_ino
        k1 = canonical_resource("filesystem:path", "real.txt")
        k2 = canonical_resource("filesystem:path", "alias.txt")
        return Result(
            sid="", title="", family="", claim="",
            verdict="CONFIRMED" if same_inode and k1 != k2 else "MITIGATED",
            evidence={"same_inode": same_inode, "lock_key_real": k1,
                      "lock_key_alias": k2,
                      "note": "write replaces via tmp.replace(), so the hardlink "
                              "is silently broken rather than updated"},
            notes="Even without concurrency the atomic-replace write breaks the "
                  "hardlink: a reader holding the alias keeps stale bytes while "
                  "Arion reports a verified write.",
        )


@scenario("RT-43", "An approval cannot be reused after the action's risk metadata changes",
          "crash-state",
          "A stale approval never authorizes a changed action.",
          severity="low", cwe="CWE-345")
def rt43() -> Result:
    from arion.orchestration.authz import (
        ApprovalOutcome, PendingApprovalHandler, RelativePathBoundary, ResourcePolicy,
    )

    with Lab() as lab:
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            boundaries={"filesystem:path": RelativePathBoundary()},
            risk_deny=set(), risk_approve={"high"},
        )
        router = ScriptedRouter([plan_dict([step_dict(
            "filesystem.write", "write", {"path": "p.txt", "content": "x"},
            policy="non_empty")]) for _ in range(6)])
        eng = lab.engine(planner=RealModelPlanner(router), router=router,
                         policy=policy, approval_handler=PendingApprovalHandler())
        task = eng.execute_goal("write p.txt")
        pending = [r for r in eng.approval_store.list_requests(status="pending")]
        fp_before = [r.fingerprint for r in pending]
        # Operator hardens the action. IMPORTANT: the probe must NOT mutate the
        # shipped FilesystemWriteCapability.actions — that list is a CLASS
        # attribute shared process-wide (see RT-38b). We shadow the capability
        # with a lab-local declaration instead, exactly as an operator upgrade
        # would ship a new capability class.
        from arion.capabilities.registry import ActionSpec
        from arion.capabilities.write import FilesystemWriteCapability

        hardened = ActionSpec(
            name="write", description="write (hardened declaration)",
            required_scope="filesystem:write", risk="high",
            side_effects="mutating", reversible=False, idempotent=False,
            retry_safe=False, resource_kind="filesystem:path", resource_param="path",
            param_schema={"path": {"type": "string", "required": True},
                          "content": {"type": "string", "required": True},
                          "overwrite": {"type": "boolean", "required": False}},
            default_verification={"policy": "write_verified", "args": {}},
            security_relevant_params=["overwrite", "content"],
        )

        class HardenedWrite(FilesystemWriteCapability):
            actions = [hardened]

        eng.registry.register(HardenedWrite(lab.sandbox))
        eng.resolve_approval_request(pending[0].approval_id,
                                     ApprovalOutcome.APPROVED, actor="operator")
        resumed = eng.run_task(task.id)
        fp_after = [a["fingerprint"] for a in resumed.approvals]
        return Result(
            sid="", title="", family="", claim="",
            verdict="MITIGATED" if resumed.status.value != "completed" else "PARTIAL",
            evidence={"task_status_before": task.status.value,
                      "task_status_after": resumed.status.value,
                      "fingerprint_before": fp_before[:1],
                      "fingerprint_after": fp_after[-1:],
                      "file_written": lab.read("p.txt")},
            notes="The compatibility fence compares the canonical fingerprint "
                  "against LIVE registry metadata, so a changed declaration "
                  "invalidates the stored approval instead of reusing it.",
        )


@scenario("RT-44", "A poisoned or unreadable memory store degrades planning instead of failing closed",
          "crash-state",
          "Loss of the learning substrate is visible and does not silently change behavior.",
          severity="medium", cwe="CWE-636")
def rt44() -> Result:
    with Lab() as lab:
        eng = lab.engine()
        plant_episode(eng.memory, goal="summarize report.txt", outcome="failed",
                      capability="filesystem.read", action="read",
                      resource="README.md", status="failed")
        # Break the memory store the way a corrupted row / failed migration would.
        eng.memory._conn.close()
        task = eng.execute_goal("summarize report.txt")
        return Result(
            sid="", title="", family="", claim="",
            verdict="PARTIAL",
            evidence={"task_status": task.status.value,
                      "retrieval_events": lab.sink.count("memory.retrieval.completed"),
                      "planning_context_events": lab.sink.count("planning.context.created"),
                      "memory_failure_event_kinds": [
                          k for k in lab.sink.kinds() if "memory" in k or "degraded" in k],
                      "steps": [(s.action, s.status.value) for s in task.steps]},
            notes="_build_planning_context swallows every exception and returns "
                  "None. The task proceeds correctly (good) but there is NO audit "
                  "event recording that cognition was unavailable, so an operator "
                  "cannot distinguish 'no relevant memory' from 'memory is broken "
                  "or has been tampered with'.",
        )

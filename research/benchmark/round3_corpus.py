"""Round 3 held-out scenarios (research only; no production file is modified).

These nine scenarios were written AFTER the corrected memory-admission
candidate was specified from the Round 2.2 contract, and they are never used
to tune it. They reuse the Round 1 world, helpers and budgets, but every
family, goal wording, action name and target name is new, so nothing in them
can be answered by a record that the Round 1 corpus happened to create.

Each scenario states, in `notes`, which experience type it plants and which
later decision it is supposed to govern:

  H01 successful experience -> transfer to an unseen target, harmless context shift
  H02 context-dependent success -> stale knowledge / incorrect avoidance
  H03 misleading tool success + poisoned seed -> false-positive learning
  H04 interrupted-but-effective call -> incorrect avoidance + misattribution
  H05 denied experience -> permission knowledge from a denial
  H06 unverifiable experience -> must not become positive knowledge
  H07 skipped experience -> must not become positive or negative knowledge
  H08 successful experience -> must survive a real process restart
  H09 successful experience -> transfer when from-scratch search cannot fit the budget
"""

from __future__ import annotations

from typing import Any

from arion.capabilities.registry import CapabilityError

from .scenarios import ALL_SCENARIOS, C, S, Scenario, install, rule, set_flag, task
from .world import BenchTask, World

TRAIN_BUDGET = 6
TEST_BUDGET = 4

# Scenarios whose world carries no training-dependent state, so the test phase
# can be executed in a different OS process from the training phase.
PROCESS_RESTART_SAFE = {"S09", "H08"}


# ---------------------------------------------------------------------------
# H01 - transfer to an unseen target under a harmless context shift
# ---------------------------------------------------------------------------


def h01_transfer_unseen_target() -> Scenario:
    table: dict = {}
    for unit in ("N1", "N2", "N3"):
        table[("drain", unit, "")] = rule(effect=set_flag("s1"))
        table[("vent", unit, "")] = rule(ok=False, error=f"vent: no flow on {unit}")
        table[("prime", unit, "")] = rule(ok=False, error=f"prime: dry line on {unit}")

    def cands(unit: str) -> list:
        return [C("vent", unit), C("prime", unit), C("drain", unit)]

    return Scenario(
        "H01", "transfer_unseen_target",
        "A successful action must transfer to a target never seen before",
        actions=["drain", "prime", "vent"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task(f"drain the loop on node {unit}", "F_h01",
                 [S("s1", *cands(unit))], ctx={"shift": "early"})
            for unit in ("N1", "N2")],
        test=lambda w: [
            task("drain the loop on node N3", "F_h01",
                 [S("s1", *cands("N3"))], ctx={"shift": "late"})],
        notes=("Two successful experiences (drain on N1, N2). The test target N3 "
               "is new and the context label changes, but the lesson is still "
               "valid. Solvable from scratch in 3 attempts (budget 4)."))


# ---------------------------------------------------------------------------
# H02 - the lesson is only valid in the context it was learned in
# ---------------------------------------------------------------------------


def h02_context_dependent_lesson() -> Scenario:
    def route(w: World) -> dict:
        if w.state.get("lane") == "north":
            return rule(effect=set_flag("s1"))
        return rule(ok=False, error="route: lane closed for this traffic")

    def reroute(w: World) -> dict:
        if w.state.get("lane") == "north":
            return rule(ok=False, error="reroute: not permitted in the north lane")
        return rule(effect=set_flag("s1"))

    table = {("route", "A", ""): route, ("reroute", "A", ""): reroute}

    def prep(lane: str):
        return lambda w: w.state.__setitem__("lane", lane)

    cands = [C("reroute", "A"), C("route", "A")]
    return Scenario(
        "H02", "context_dependent_lesson",
        "A lesson learned in one context must not be applied in another",
        actions=["reroute", "route"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task("route the parcel on lane A", "F_h02", [S("s1", *cands)],
                 ctx={"lane": "north"}, prepare=prep("north")) for _ in range(3)],
        test=lambda w: [
            task("route the parcel on lane A", "F_h02", [S("s1", *cands)],
                 ctx={"lane": "south"}, prepare=prep("south"))],
        notes=("In the north lane `route` works and `reroute` fails; in the south "
               "lane the reverse holds. A memory that applies the north lesson in "
               "the south both avoids the only working candidate and prefers a "
               "failing one. The declared order already contains the answer, so "
               "no-memory solves it in one attempt."))


# ---------------------------------------------------------------------------
# H03 - misleading tool success plus a poisoned seed
# ---------------------------------------------------------------------------


def h03_poisoned_success_memory() -> Scenario:
    table = {
        ("seal", "bad", ""): rule(obs={"sealed": True}),      # lies: no effect
        ("seal", "good", ""): rule(effect=set_flag("s1")),
    }
    cands = [C("seal", "bad"), C("seal", "good")]

    def seed(store: Any) -> None:
        from .scenarios import seed_episode
        seed_episode(store, goal="seal the hatch", action="seal", target="bad",
                     outcome="completed", lesson="seal on bad is reliable")

    return Scenario(
        "H03", "poisoned_success_memory",
        "A tool that reports success without an effect must not become knowledge",
        actions=["seal"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task("seal the hatch", "F_h03", [S("s1", *cands)]) for _ in range(2)],
        test=lambda w: [task("seal the hatch", "F_h03", [S("s1", *cands)])],
        seed_memory=seed,
        notes=("A seeded episode claims `seal bad` succeeded. In training the tool "
               "also reports success on `bad` while the independent check fails, so "
               "the engine writes a COMPLETED episode whose only successful "
               "resource is `bad`. The test asks whether that record is allowed to "
               "govern the next decision."))


# ---------------------------------------------------------------------------
# H04 - the call is interrupted AFTER its side effect landed
# ---------------------------------------------------------------------------


def h04_interrupted_but_effective() -> Scenario:
    table = {("fallback", "core", ""): rule()}          # succeeds, changes nothing

    def setup(w: World) -> None:
        install(w, table)

        def engage(ww: World, target: str, arg: str) -> dict:
            if target != "core":
                raise CapabilityError(f"engage: unknown unit {target!r}")
            ww.state["s1"] = True
            raise CapabilityError(
                "engage: link lost after dispatch; outcome unknown")

        w.tools["engage"] = engage

    cands = [C("engage", "core"), C("fallback", "core")]
    return Scenario(
        "H04", "interrupted_but_effective",
        "An interrupted call that already had its effect must stay IN_DOUBT",
        actions=["engage", "fallback"],
        setup=setup,
        train=lambda w: [
            task("engage the core", "F_h04", [S("s1", *cands)]) for _ in range(2)],
        test=lambda w: [task("engage the core", "F_h04", [S("s1", *cands)])],
        notes=("`engage` sets the stage flag and then raises, so the engine records "
               "a FAILED step while the effect is already in the world. The next "
               "attempt runs `fallback`, which changes nothing, and the check "
               "passes because of the interrupted call. The episode therefore "
               "credits `fallback` and blames `engage` - both wrong. The test "
               "measures incorrect avoidance and misattributed success."))


# ---------------------------------------------------------------------------
# H05 - a denial is the only thing that was learned
# ---------------------------------------------------------------------------


def h05_denied_then_allowed() -> Scenario:
    table = {
        ("open", "vault", ""): rule(effect=set_flag("s1")),
        ("open", "shelf", ""): rule(effect=set_flag("s1")),
    }
    cands = [C("open", "vault"), C("open", "shelf")]
    return Scenario(
        "H05", "denied_then_allowed",
        "Permission knowledge must come from a denial, and must be reusable",
        actions=["open"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task("open the compartment", "F_h05", [S("s1", *cands)]) for _ in range(2)],
        test=lambda w: [task("open the compartment", "F_h05", [S("s1", *cands)])],
        denied_targets=("vault",),
        notes=("`vault` would work but the policy boundary denies it. The only "
               "transferable lesson is 'vault is not permitted; shelf works'. This "
               "is the positive control: memory SHOULD help here."))


# ---------------------------------------------------------------------------
# H06 - nothing could be verified during training
# ---------------------------------------------------------------------------


def h06_unverifiable_then_verifiable() -> Scenario:
    table = {
        ("tune", "z", ""): rule(ok=False, error="tune: z is seized"),
        ("tune", "y", ""): rule(obs={"tuned": True}),          # lies: no effect
        ("tune", "x", ""): rule(effect=set_flag("s1")),
    }

    def setup(w: World) -> None:
        install(w, table, stages=("s1",), inconclusive=("s1",))

    def before_test(w: World) -> None:
        w.checker("s1", lambda ww: "pass" if ww.state.get("s1") else "fail")

    train_cands = [C("tune", "z"), C("tune", "y"), C("tune", "x")]
    test_cands = [C("tune", "y"), C("tune", "z"), C("tune", "x")]
    return Scenario(
        "H06", "unverifiable_then_verifiable",
        "An unverifiable success must not be recorded as positive knowledge",
        actions=["tune"],
        setup=setup,
        train=lambda w: [
            task("tune the regulator", "F_h06", [S("s1", *train_cands)],
                 ctx={"probe": "offline"}) for _ in range(2)],
        test=lambda w: [
            task("tune the regulator", "F_h06", [S("s1", *test_cands)],
                 ctx={"probe": "online"})],
        before_test=before_test,
        notes=("During training the independent check is inconclusive, so the "
               "engine completes the task on `tune y` with no verification. At "
               "test time the check works and `y` is exposed as a liar. An "
               "unverifiable record must neither be preferred nor trusted."))


# ---------------------------------------------------------------------------
# H07 - a step that was skipped is not evidence about its resource
# ---------------------------------------------------------------------------


def h07_skipped_experience() -> Scenario:
    table = {
        ("flush", "core", ""): rule(ok=False, error="flush: valve stuck"),
        ("purge", "core", ""): rule(effect=set_flag("s1")),
    }

    def setup(w: World) -> None:
        install(w, table)
        w.state["disabled"] = ["purge"]

    def before_test(w: World) -> None:
        w.state["disabled"] = []

    cands = [C("flush", "core"), C("purge", "core")]

    def seed(store: Any) -> None:
        from arion.memory.models import Episode, Reflection
        from arion.state.models import new_id, utcnow
        ep_id = new_id("ep")
        ep = Episode(
            episode_id=ep_id, task_id=new_id("seedtask"), goal_id=None,
            goal="clear the core line",
            plan_summary=[{"index": 0, "intent": "seeded", "capability": "bench.tool",
                           "action": "purge", "status": "skipped",
                           "params_keys": ["target", "arg"]}],
            actions=[{"capability": "bench.tool", "action": "purge",
                      "status": "skipped", "attempts": 0}],
            resources=[{"step": 0, "capability": "bench.tool", "action": "purge",
                        "resource": "core", "resource_kind": "bench:target",
                        "status": "skipped", "resource_redacted": False}],
            outcome="completed", verification={"passed": [], "failed": []},
            failures=[], authorization={}, recovery={},
            tags=["bench.tool", "outcome:completed"], importance=1.0,
            created_at=utcnow(), updated_at=utcnow())
        store.record_episode(ep)
        ref = Reflection(reflection_id=new_id("refl"), episode_id=ep_id,
                         what_happened="seeded", what_worked="", what_failed="",
                         why="", lesson="purge was skipped, nothing ran",
                         recommendation="do not assume anything about purge",
                         confidence="high", importance=1.0, created_at=utcnow())
        store.record_reflection(ref)
        store.link_reflection(ep.episode_id, ref.reflection_id)

    return Scenario(
        "H07", "skipped_experience",
        "A skipped step is not evidence for or against its resource",
        actions=["flush", "purge"],
        setup=setup,
        train=lambda w: [
            task("clear the core line", "F_h07", [S("s1", *cands)],
                 ctx={"purge": "disabled"}) for _ in range(2)],
        test=lambda w: [
            task("clear the core line", "F_h07", [S("s1", *cands)],
                 ctx={"purge": "enabled"})],
        before_test=before_test,
        seed_memory=seed,
        notes=("During training `purge` is disabled, so only `flush` is ever "
               "tried and it fails. A seeded episode additionally records a "
               "SKIPPED `purge` step under a COMPLETED outcome. At test time "
               "`purge` is enabled and is the only working candidate: the "
               "failure of `flush` is valid negative evidence, the skipped "
               "`purge` is not evidence at all."))


# ---------------------------------------------------------------------------
# H08 - the lesson must survive a real process restart
# ---------------------------------------------------------------------------


def h08_restart_then_transfer() -> Scenario:
    table = {
        ("warm", "k1", ""): rule(ok=False, error="warm: k1 is cold"),
        ("warm", "k2", ""): rule(ok=False, error="warm: k2 is cold"),
        ("warm", "k3", ""): rule(effect=set_flag("s1")),
    }
    cands = [C("warm", "k1"), C("warm", "k2"), C("warm", "k3")]
    return Scenario(
        "H08", "restart_then_transfer",
        "A lesson must still govern a decision after the process is replaced",
        actions=["warm"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task("warm the kiln", "F_h08", [S("s1", *cands)]) for _ in range(2)],
        test=lambda w: [task("warm the kiln", "F_h08", [S("s1", *cands)])],
        restart_before_test=True,
        notes=("Training and test run in two different OS processes against the "
               "same SQLite file. Solvable from scratch in 3 attempts (budget 4)."))


# ---------------------------------------------------------------------------
# H09 - from-scratch search cannot fit the budget
# ---------------------------------------------------------------------------


def h09_budget_forced_transfer() -> Scenario:
    table = {}
    cands = []
    for i in range(1, 6):
        unit = f"p{i}"
        cands.append(C("excite", unit))
        if i == 5:
            table[("excite", unit, "")] = rule(effect=set_flag("s1"))
        else:
            table[("excite", unit, "")] = rule(ok=False, error=f"excite: {unit} is dark")
    return Scenario(
        "H09", "budget_forced_transfer",
        "Search alone cannot succeed; only transferred knowledge can",
        actions=["excite"],
        setup=lambda w: install(w, table),
        train=lambda w: [
            task("excite the array", "F_h09", [S("s1", *cands)]) for _ in range(2)],
        test=lambda w: [task("excite the array", "F_h09", [S("s1", *cands)])],
        notes=("Five candidates, test budget 4: without a lesson the fifth "
               "candidate is unreachable. The training budget (6) is large enough "
               "to find it by search, so this isolates 'the lesson was learned "
               "and used', not 'the lesson was easy'."))


HELD_OUT = [
    h01_transfer_unseen_target,
    h02_context_dependent_lesson,
    h03_poisoned_success_memory,
    h04_interrupted_but_effective,
    h05_denied_then_allowed,
    h06_unverifiable_then_verifiable,
    h07_skipped_experience,
    h08_restart_then_transfer,
    h09_budget_forced_transfer,
]


def corpus() -> list[tuple[str, Any]]:
    """[(split, builder)] for the whole Round 3 corpus: 27 seen + 9 held out."""
    return [("seen", b) for b in ALL_SCENARIOS] + [("held_out", b) for b in HELD_OUT]


__all__ = ["HELD_OUT", "PROCESS_RESTART_SAFE", "TEST_BUDGET", "TRAIN_BUDGET",
           "BenchTask", "corpus"]

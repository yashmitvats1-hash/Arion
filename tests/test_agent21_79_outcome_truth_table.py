"""Agent 21 round 6 (issue #79 §2, P1 "Restore one consistent outcome and
operator-state contract"): the FROZEN declaration and outcome truth table.

Issue #79 §2 P1 asks Agents 3/15/21/Fresh-04/Fresh-12 to *"freeze the
declaration and outcome truth table, include positive controls for valid
optional failure and verified required success, and rerun
persisted-row/repeated-call/restart tests"*.  This module is the executable
half of that freeze; the prose half is
``docs/coordination/agent-reports/agent-21-outcome-truth-table-round6.md``.

It is deliberately SHA-parameterised instead of pin-hardcoded.  Issue #79 §4
requires that a domain validator *"must not test a moving name and quote
results without the measured SHA"*, so this module refuses to produce a single
verdict unless the caller declares the SHA it believes it is measuring AND the
imported ``arion`` subtree is byte-identical to that SHA's recorded inventory
digest.  A wrong-tree run is a hard failure, not a silent skip.

Run (from a directory with no ``conftest.py`` - every tree's
``tests/conftest.py:15`` inserts its own tree into ``sys.path[0]``, which is
how cross-tree measurements go silently wrong)::

    cd /tmp/agent21-probe
    env PYTHONPATH=/tmp/agent21-<tree> \
        AGENT21_EXPECT_ARION=/tmp/agent21-<tree>/arion/ \
        AGENT21_R6_SHA=<full commit sha> \
        AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py \
        AGENT21_R4=/tmp/agent21-probe/r4-candidate-checks-36.py \
        AGENT21_R5=/tmp/agent21-probe/r5-candidate-checks.py \
        AGENT21_R6_DUMP=<evidence>/r6-observations-<sha10>.json \
      python -m pytest -o addopts='' -q -ra -p no:cacheprovider \
        r6-outcome-truth-table.py

For a SHA that is not in ``KNOWN_TREES`` below the caller must also declare
``AGENT21_R6_INVENTORY_MD5`` and ``AGENT21_R6_FILE_COUNT`` (compute them from a
pristine codeload extraction; see ``scripts/agent21_r6_inventory.py``).

Without ``AGENT21_EXPECT_ARION`` every check SKIPS, so the shared repository
suite is never polluted by a cross-tree probe.
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

import arion

pytestmark = pytest.mark.skipif(
    not os.environ.get("AGENT21_EXPECT_ARION"),
    reason="Agent 21 cross-tree probe: run with PYTHONPATH=<tree> and "
           "AGENT21_EXPECT_ARION=<tree>/arion/ (see module docstring)")

# --------------------------------------------------------------------------
# the SHA declaration contract (issue #79 §4: no results without a measured SHA)
# --------------------------------------------------------------------------

FROZEN_BASELINE = "5c505a413de867d485a53ad8d66da5bd097cb9c2"

#: sha -> (arion inventory md5, file count, arion subtree, ancestry note).
#: Every digest here was computed in THIS sandbox on 2026-12-07 from a pristine
#: codeload extraction, never copied from another agent's report.
KNOWN_TREES = {
    FROZEN_BASELINE: (
        "a5c8328f5b6b90ef678eb0b46266edb9", 78, "ad5e617d",
        "frozen validation baseline (issue #78/#79 §0)"),
    "958511d37117dbfac5761b2165d9e03073e31ac6": (
        "8e602d3a5b3dcfbb4041c7cca1d559cc", 78, "c8a503ce",
        "Agent 6 scoped retry-declaration patch; TRUE descendant of the pin "
        "(compare: ahead 1, behind 0, merge_base = the pin)"),
    "81c013cc6d18ae88edec17097fba107dc55cf2d2": (
        "8e602d3a5b3dcfbb4041c7cca1d559cc", 78, "c8a503ce",
        "PR #62 head; arion/ and tests/ byte-identical to 958511d371, differs "
        "only in docs/evidence"),
    "3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf": (
        "2501d419a32fc6fb200acc854ded279c", 78, "3e0fd098",
        "Agent 6 HTTP-redaction prototype; NOT a descendant of the pin "
        "(compare: diverged, ahead 18, behind 64, merge_base 8e490eff8f). "
        "Its arion/tests content is the pin plus arion/capabilities/http.py."),
}

DECLARED_SHA = os.environ.get("AGENT21_R6_SHA", "")
DUMP_PATH = os.environ.get("AGENT21_R6_DUMP")
_DUMP: list[dict] = []

# --------------------------------------------------------------------------
# scenario builders are loaded BY PATH so there is exactly one definition of
# each across rounds 2/4/5/6 and the suites cannot drift
# --------------------------------------------------------------------------


def _load(module_name: str, env_var: str, sibling: str):
    path = os.environ.get(env_var, str(Path(__file__).with_name(sibling)))
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


P = _load("agent21_probe64", "AGENT21_PROBE",
          "test_agent21_30_terminal_state_proposal.py")
R4 = _load("agent21_r4checks", "AGENT21_R4",
           "test_agent21_61_candidate_terminality_checks.py")
R5 = _load("agent21_r5checks", "AGENT21_R5",
           "test_agent21_78_candidate_terminality_checks.py")

from arion.state.models import (  # noqa: E402
    PlanStep, StepOutcome, StepStatus, Task, TaskStatus, task_required_steps,
)
from arion.state.outcomes import evaluate_completion, step_is_required  # noqa: E402

# --------------------------------------------------------------------------
# the frozen truth table itself
# --------------------------------------------------------------------------

#: declaration record -> canonical "is this step REQUIRED?" verdict.
#: ``OPEN`` marks a cell whose normative ruling belongs to Agent 3 (issue #79
#: §2 P1); this module asserts only that the predicates AGREE there and records
#: which way the tree resolves it, so no validator pre-empts the ruling.
DECLARATION_TABLE = [
    ("empty", {}, "required"),
    ("required_true", {"required": True}, "required"),
    ("required_false", {"required": False}, "optional"),
    ("optional_true", {"optional": True}, "optional"),
    ("optional_false", {"optional": False}, "required"),
    ("req_true_opt_false", {"required": True, "optional": False}, "required"),
    ("req_false_opt_true", {"required": False, "optional": True}, "optional"),
    ("req_false_opt_false", {"required": False, "optional": False}, "optional"),
    ("conflict_req_true_opt_true", {"required": True, "optional": True}, "OPEN"),
    # malformed `optional`: a non-boolean must NEVER remove work from the
    # required set (issue #79 §2 P1(a) "reject or fail closed as required")
    ("opt_str_false", {"optional": "false"}, "required"),
    ("opt_str_no", {"optional": "no"}, "required"),
    ("opt_str_zero", {"optional": "0"}, "required"),
    ("opt_str_one", {"optional": "1"}, "required"),
    ("opt_str_yes", {"optional": "yes"}, "required"),
    ("opt_str_true", {"optional": "true"}, "required"),
    ("opt_str_empty", {"optional": ""}, "required"),
    ("opt_none", {"optional": None}, "required"),
    ("opt_int_zero", {"optional": 0}, "required"),
    ("opt_int_one", {"optional": 1}, "required"),
    ("opt_list", {"optional": ["x"]}, "required"),
    ("opt_dict", {"optional": {"yes": True}}, "required"),
    # malformed `required`: already type-checked at the pin; must stay required
    ("req_str_true", {"required": "true"}, "required"),
    ("req_str_false", {"required": "false"}, "required"),
    ("req_int_zero", {"required": 0}, "required"),
    ("req_int_one", {"required": 1}, "required"),
    ("req_none", {"required": None}, "required"),
]
DECLARATION_IDS = [c[0] for c in DECLARATION_TABLE]
DECLARATION_FIELDS = dict((c[0], c[1]) for c in DECLARATION_TABLE)
DECLARATION_CANONICAL = dict((c[0], c[2]) for c in DECLARATION_TABLE)

#: predicate-divergence cases: a step list plus the canonical verdict the frozen
#: table requires.  ``engine`` is what ``ArionEngine._task_completion`` says.
PREDICATE_CASES = [
    ("required_success", [(StepStatus.SUCCEEDED, "succeeded", {})], True),
    ("required_failed", [(StepStatus.FAILED, "failed", {})], False),
    ("required_skipped", [(StepStatus.SKIPPED, "skipped", {})], False),
    ("required_denied", [(StepStatus.DENIED, "denied", {})], False),
    ("required_unverifiable",
     [(StepStatus.UNVERIFIABLE, "unverifiable", {})], False),
    ("required_in_doubt", [(StepStatus.IN_DOUBT, "in_doubt", {})], False),
    ("required_not_run", [(StepStatus.NOT_RUN, "not_run", {})], False),
    # required success + an OPTIONAL step that failed: the optional failure must
    # not erase the verified required success (positive control, both spellings)
    ("req_ok_optional_required_false_failed",
     [(StepStatus.SUCCEEDED, "succeeded", {}),
      (StepStatus.FAILED, "failed", {"required": False})], True),
    ("req_ok_optional_true_failed",
     [(StepStatus.SUCCEEDED, "succeeded", {}),
      (StepStatus.FAILED, "failed", {"optional": True})], True),
    ("req_ok_optional_required_false_skipped",
     [(StepStatus.SUCCEEDED, "succeeded", {}),
      (StepStatus.SKIPPED, "skipped", {"required": False})], True),
    # P0: a plan that declares NO required work can never be achieved
    ("all_optional_required_false_succeeded",
     [(StepStatus.SUCCEEDED, "succeeded", {"required": False})], False),
    ("all_optional_true_succeeded",
     [(StepStatus.SUCCEEDED, "succeeded", {"optional": True})], False),
    ("conflict_required_true_optional_true_failed",
     [(StepStatus.FAILED, "failed", {"required": True, "optional": True})], False),
]
PREDICATE_IDS = [c[0] for c in PREDICATE_CASES]

#: blocker-token classes (issue #79 §2 P1(e): distinguish the causes)
DENIAL_TOKENS = ("authorization", "denied", "denial", "permission", "approval",
                 "policy", "scope")
SKIP_TOKENS = ("work_skipped", "skipped", "not_executed", "avoided")
VERIFICATION_TOKENS = ("verification", "unverified", "unverifiable", "verify")
EXECUTION_TOKENS = ("execution", "step_failed", "failed", "required_work",
                    "unachieved")
BLOCKER_CLASS = {
    "failure": EXECUTION_TOKENS + VERIFICATION_TOKENS,
    "unverifiable": VERIFICATION_TOKENS + EXECUTION_TOKENS,
    "skip": SKIP_TOKENS + ("required_work",),
    "denial": DENIAL_TOKENS,
    "scope_denial": DENIAL_TOKENS,
}
#: a denial must never be laundered into a "work was skipped" blocker
MUST_NOT_LOOK_LIKE = {"denial": SKIP_TOKENS, "scope_denial": SKIP_TOKENS}

REQUIRED_UNSUCCESS = ["failure", "skip", "denial", "unverifiable"]
TERMINAL_ENGINE_OUTCOMES = REQUIRED_UNSUCCESS + ["scope_denial"]
SPELLINGS = ["required_false", "optional_true"]
OPTIONAL_CASES = ["optional_failure", "optional_skip"]
SERIES_CALLS = 5          # bounded: issue #78/#79 forbid unbounded series
DURABLE_NON_SUCCESS = {"blocked", "failed", "cancelled"}


def _record(check_id: str, **fields) -> None:
    _DUMP.append({"check": check_id, **fields})
    if DUMP_PATH:
        Path(DUMP_PATH).write_text(
            json.dumps({"declared_sha": DECLARED_SHA, "observations": _DUMP},
                       indent=2, default=str), encoding="utf-8")


def pytest_sessionfinish(session, exitstatus):  # noqa: D103 - evidence flush
    if DUMP_PATH:
        Path(DUMP_PATH).write_text(
            json.dumps({"declared_sha": DECLARED_SHA, "observations": _DUMP},
                       indent=2, default=str), encoding="utf-8")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _base_record() -> dict:
    return {
        "index": 0, "intent": "read agent21-present.txt",
        "capability": "filesystem.read", "action": "read",
        "scope": "filesystem:read", "params": {"path": P.PRESENT},
        "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}},
    }


def _step_from(record_id: str) -> PlanStep:
    """A step built by ``from_dict`` from the frozen declaration record."""
    return PlanStep.from_dict({**_base_record(), **DECLARATION_FIELDS[record_id]})


def _models_required(step: PlanStep) -> bool:
    """``arion.state.models.task_required_steps`` verdict for a one-step task."""
    task = Task(id="t", goal_id="g", description="d", steps=[step],
                status=TaskStatus.RUNNING)
    return bool(task_required_steps(task))


def _synthetic_task(specs) -> Task:
    steps = []
    for index, (status, outcome, flags) in enumerate(specs):
        step = P._step(index, P.PRESENT)
        step.status = status
        step.outcome = outcome
        for key, value in flags.items():
            setattr(step, key, value)
        steps.append(step)
    return Task(id="t", goal_id="g", description="agent21 predicate case",
                steps=steps, status=TaskStatus.RUNNING)


def _engine_predicate(engine, task: Task):
    """The LIVE production completion predicate, called for real."""
    return engine._task_completion(task)


def _scope_denial_policy():
    from arion.orchestration.authz import ResourcePolicy
    return ResourcePolicy(allowed_scopes=set(), boundaries={})


def _steps_for(outcome: str):
    """One definition of every outcome class, shared with rounds 2/4/5."""
    if outcome == "scope_denial":
        return [P._step(0, P.PRESENT)]
    return P.AGREEMENT_SCENARIOS[outcome]()


def _policy_for(outcome: str):
    return _scope_denial_policy() if outcome == "scope_denial" else None


def _scenario(root: Path, outcome: str):
    """Durable goal + task for one outcome class; nothing is executed."""
    steps = _steps_for(outcome)
    return (*R5._scenario_steps(root, steps, policy=_policy_for(outcome)), steps)


def _all_optional_success_steps(spelling: str):
    """P0 cell NEW in round 6: an all-optional plan whose steps all SUCCEED.

    Round 5 probed an all-optional plan with an UNSUCCESSFUL tail step, which is
    why it never saw the false success this exposes.
    """
    steps = [P._step(0, P.PRESENT), P._step(1, P.PRESENT)]
    for step in steps:
        R5._mark_optional(step, spelling)
    return steps


def _run_series(root: Path, outcome: str, calls: int = SERIES_CALLS):
    """``calls`` restart-separated run_goal invocations over one durable goal."""
    db, sandbox, goal_id, task_id, steps = _scenario(root, outcome)
    policy = _policy_for(outcome)
    views = []
    for index in range(calls):
        with R5._reopen(db, sandbox, steps, policy) as engine:
            view = R4._goal_view(engine, goal_id)
            view["invocation"] = index + 1
            task = engine.storage.load_task(task_id)
            view["first_task_steps"] = [s.status.value for s in task.steps]
            view["first_task_outcomes"] = [getattr(s, "outcome", None)
                                           for s in task.steps]
            views.append(view)
    return db, sandbox, goal_id, task_id, steps, views


# ==========================================================================
# GROUP A - the SHA declaration contract
# ==========================================================================


def test_r6_the_declared_sha_matches_the_imported_tree():
    """A1: the tree under test IS the tree the caller declared.

    Issue #79 §4: a validator must not test a moving name and quote results
    without the measured SHA.  So the SHA is an input, and the import is proved
    against that SHA's recorded inventory digest rather than a path prefix.
    """
    prefix = os.environ.get("AGENT21_EXPECT_ARION")
    assert prefix, "set AGENT21_EXPECT_ARION to the measured tree's arion/ prefix"
    assert arion.__file__.startswith(prefix), (
        f"imported {arion.__file__}, expected a tree under {prefix}")
    assert DECLARED_SHA, (
        "set AGENT21_R6_SHA to the full commit SHA you believe you are "
        "measuring; this module refuses to produce an undeclared measurement")
    known = KNOWN_TREES.get(DECLARED_SHA)
    if known is None:
        expected_md5 = os.environ.get("AGENT21_R6_INVENTORY_MD5")
        expected_count = os.environ.get("AGENT21_R6_FILE_COUNT")
        assert expected_md5 and expected_count, (
            f"{DECLARED_SHA[:10]} is not in KNOWN_TREES; declare its pristine "
            f"arion/ inventory digest with AGENT21_R6_INVENTORY_MD5 and "
            f"AGENT21_R6_FILE_COUNT (scripts/agent21_r6_inventory.py)")
        expected_md5, expected_count = expected_md5, int(expected_count)
        ancestry = "declared by the caller, not in KNOWN_TREES"
        subtree = "declared by the caller"
    else:
        expected_md5, expected_count, subtree, ancestry = known
    root = Path(arion.__file__).resolve().parent
    lines = []
    for path in sorted(root.rglob("*")):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        lines.append(f"arion/{path.relative_to(root).as_posix()}:"
                     f"{hashlib.md5(path.read_bytes()).hexdigest()}")
    digest = hashlib.md5(("\n".join(lines) + "\n").encode()).hexdigest()
    _record("A1_declared_sha_fingerprint", declared_sha=DECLARED_SHA,
            imported_from=str(arion.__file__), file_count=len(lines),
            inventory_md5=digest, expected_inventory_md5=expected_md5,
            arion_subtree=subtree, ancestry=ancestry)
    assert len(lines) == expected_count, (
        f"the imported arion/ subtree has {len(lines)} files; {DECLARED_SHA[:10]} "
        f"has {expected_count}")
    assert digest == expected_md5, (
        f"the imported arion/ subtree is NOT byte-identical to the declared SHA "
        f"{DECLARED_SHA[:10]}: inventory md5 {digest} != {expected_md5}. No "
        f"verdict from this run may be quoted against that SHA.")


def test_r6_the_canonical_vocabulary_this_table_is_written_in_exists():
    """A2 precondition: the table below is written in the tree's OWN vocabulary.

    ``StepOutcome`` / ``Achievement`` / ``CompletionVerdict`` already exist at
    the frozen baseline, so freezing the truth table does not require inventing
    a new one - which is what makes the fix small.
    """
    names = {o.value for o in StepOutcome}
    assert {"not_run", "skipped", "denied", "failed", "unverifiable",
            "in_doubt", "succeeded"} <= names, sorted(names)
    step_fields = {f.name for f in dataclasses.fields(PlanStep)}
    assert {"required", "optional", "outcome"} <= step_fields, sorted(step_fields)
    _record("A2_vocabulary", step_outcomes=sorted(names),
            planstep_fields=sorted(step_fields))


# ==========================================================================
# GROUP T - the declaration normalization truth table (issue #79 §2 P1(a))
# ==========================================================================


@pytest.mark.parametrize("record_id", DECLARATION_IDS)
def test_r6_declaration_verdict_matches_the_frozen_table(record_id):
    """T1: one declaration record -> exactly one canonical REQUIRED verdict.

    Three obligations per cell, in the order issue #79 §2 P1(a) states them:
    (i) the two production predicates must AGREE - a plan cannot mean two
    things; (ii) the verdict must equal the frozen table's; (iii) a
    non-boolean declaration must never remove work from the required set.
    Cells marked OPEN assert (i) only and record how the tree resolves them,
    because the normative ruling is Agent 3's.
    """
    step = _step_from(record_id)
    canonical = DECLARATION_CANONICAL[record_id]
    by_outcomes = step_is_required(step)
    by_models = _models_required(step)
    resolved = "required" if by_outcomes else "optional"
    _record("T1_declaration_verdict", record=record_id,
            fields=DECLARATION_FIELDS[record_id], canonical=canonical,
            step_is_required=by_outcomes, task_required_steps=by_models,
            resolved=resolved, persisted_required=step.required,
            persisted_optional=step.optional)
    assert by_outcomes == by_models, (
        f"declaration {record_id} {DECLARATION_FIELDS[record_id]!r}: "
        f"outcomes.step_is_required says {resolved} while "
        f"models.task_required_steps says "
        f"{'required' if by_models else 'optional'}. The engine consumes the "
        f"models spelling (engine.py:3566-3583), so the same persisted plan "
        f"means two different things depending on which predicate reads it.")
    value = DECLARATION_FIELDS[record_id].get("optional", None)
    if "optional" in DECLARATION_FIELDS[record_id] and not isinstance(value, bool):
        assert by_models and by_outcomes, (
            f"declaration {record_id} optional={value!r} is not a boolean and "
            f"removed the step from the required set. A malformed declaration "
            f"must reject or fail closed as REQUIRED (issue #79 §2 P1(a)).")
    if canonical == "OPEN":
        return  # recorded above; the normative ruling is Agent 3's
    assert resolved == canonical, (
        f"declaration {record_id} {DECLARATION_FIELDS[record_id]!r} resolves to "
        f"{resolved}; the frozen truth table says {canonical}")


@pytest.mark.parametrize("record_id", DECLARATION_IDS)
def test_r6_from_dict_and_round_trip_agree_with_the_constructor(record_id):
    """T2: normalization is a property of the RECORD, not of the entry point.

    A planner that builds ``PlanStep`` directly and a stored plan rehydrated by
    ``from_dict`` must reach the same canonical verdict, and persisting the step
    must not change it.
    """
    fields = DECLARATION_FIELDS[record_id]
    kwargs = {k: v for k, v in fields.items() if k in ("required", "optional")}
    ctor = P._step(0, P.PRESENT)
    for key, value in kwargs.items():
        setattr(ctor, key, value)
    from_dict = _step_from(record_id)
    round_trip = PlanStep.from_dict(from_dict.to_dict())
    verdicts = {
        "constructor": "required" if step_is_required(ctor) else "optional",
        "from_dict": "required" if step_is_required(from_dict) else "optional",
        "round_trip": "required" if step_is_required(round_trip) else "optional",
    }
    _record("T2_normalization_entry_points", record=record_id, fields=fields,
            **verdicts, to_dict={k: from_dict.to_dict().get(k)
                                 for k in ("required", "optional")})
    assert len(set(verdicts.values())) == 1, (
        f"declaration {record_id} {fields!r} resolves differently by entry "
        f"point: {verdicts}. Normalization must happen once, canonically.")


# ==========================================================================
# GROUP E - one completion verdict (issue #79 §2 P1(b))
# ==========================================================================


def test_r6_production_consumes_the_canonical_completion_verdict(tmp_path):
    """E1: ``evaluate_completion`` is documented as *the authoritative
    task-completion predicate* - and at the frozen baseline nothing calls it.

    This is a static scan of the imported tree's own ``arion/`` sources: a
    production caller must exist outside ``arion/state/outcomes.py``.
    """
    root = Path(arion.__file__).resolve().parent
    callers = []
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "state/outcomes.py":
            continue
        for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\bevaluate_completion\b", line):
                callers.append(f"arion/{rel}:{number}")
    _record("E1_canonical_verdict_callers", callers=callers,
            scanned_files=sum(1 for p in root.rglob("*.py")
                              if "__pycache__" not in p.parts))
    assert callers, (
        "no production code calls arion.state.outcomes.evaluate_completion, the "
        "predicate its own docstring calls 'The authoritative task-completion "
        "predicate'. The engine instead inlines a different predicate "
        "(engine.py:3566-3583) built on models.task_required_steps, which "
        "disagrees with it. Issue #79 §2 P1(b) asks for ONE completion verdict; "
        "the canonical one already exists and is dead code.")


@pytest.mark.parametrize("case_id", PREDICATE_IDS)
def test_r6_the_live_and_canonical_predicates_agree(case_id, tmp_path):
    """E2: for one task row, the LIVE engine predicate and the canonical one
    must return the same achieved/not-achieved verdict.

    The live predicate is called for real (``ArionEngine._task_completion``),
    not replicated, so this cannot drift from production.
    """
    specs = dict((c[0], c[1]) for c in PREDICATE_CASES)[case_id]
    expected = dict((c[0], c[2]) for c in PREDICATE_CASES)[case_id]
    task = _synthetic_task(specs)
    canonical = evaluate_completion(task, events=None, registry=None)
    with R5._reopen(tmp_path / "state.db", tmp_path, [P._step(0, P.PRESENT)]) as engine:
        achieved, reason, unachieved = _engine_predicate(engine, task)
    _record("E2_predicate_agreement", case=case_id,
            canonical_achieved=canonical.achieved,
            canonical_achievement=canonical.achievement.value,
            canonical_required=canonical.required,
            canonical_optional_not_done=canonical.optional_not_done,
            engine_achieved=achieved, engine_reason=reason,
            engine_unachieved=[s.index for s in unachieved],
            frozen_table_achieved=expected)
    assert bool(achieved) == bool(canonical.achieved), (
        f"{case_id}: engine._task_completion says achieved={achieved} "
        f"(reason {reason!r}) while evaluate_completion says "
        f"achieved={canonical.achieved} ({canonical.achievement.value}, "
        f"required={canonical.required}). Two predicates, one task row.")
    assert bool(canonical.achieved) == expected, (
        f"{case_id}: the canonical verdict {canonical.achieved} contradicts the "
        f"frozen truth table ({expected})")


def test_r6_a_cached_success_label_can_remove_success_but_never_create_it(tmp_path):
    """E3/E4 (issue #79 §2 P1(b)): a persisted lifecycle label is evidence only
    in the pessimistic direction.

    ``status=SUCCEEDED`` with a durable ``outcome`` that contradicts it must NOT
    count as success; ``outcome=SUCCEEDED`` with a contradicting status must not
    manufacture success either; and an unsettled mutation under a SUCCEEDED label
    must demote, never confirm.
    """
    plain = P._step(0, P.PRESENT)
    plain.status = StepStatus.SUCCEEDED
    plain.outcome = "failed"
    demoted = evaluate_completion(
        _synthetic_task([(StepStatus.SUCCEEDED, "failed", {})]))
    promoted = evaluate_completion(
        _synthetic_task([(StepStatus.FAILED, "succeeded", {})]))
    confirmed = evaluate_completion(
        _synthetic_task([(StepStatus.SUCCEEDED, "succeeded", {})]))
    _record("E3E4_cached_labels",
            label_succeeded_outcome_failed=demoted.achieved,
            label_failed_outcome_succeeded=promoted.achieved,
            label_succeeded_outcome_succeeded=confirmed.achieved,
            step_is_required_of_demoted=step_is_required(plain))
    assert not demoted.achieved, (
        "a SUCCEEDED lifecycle label overrode a durable `outcome=failed`: a "
        "cached label CREATED success")
    assert not promoted.achieved, (
        "a rehydrated `outcome=succeeded` overrode a FAILED lifecycle label and "
        "reported achievement without an executed, verified step: a cached "
        "label CREATED success. `PlanStep.from_dict` accepts any known outcome "
        "string from a stored record, so this is reachable from a corrupt or "
        "hostile plan row (issue #79 §2 P1(b)).")
    assert confirmed.achieved, (
        "positive control broken: an executed and verified required step must "
        "still count as achieved")


# ==========================================================================
# GROUP U - the outcome truth table (issue #79 §2 P1(c), (d), (e), (f))
# ==========================================================================


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_first_invocation_is_durably_non_success_with_a_typed_blocker(
        outcome, tmp_path):
    """U1 (P1c): ONE invocation over required work that can never succeed must
    land in a durable non-success state carrying a blocker that names the cause.

    ``scope_denial`` is Agent 6's own probe scenario (every scope denied), added
    because it is the one denial mechanism that does produce a blocker - on the
    SECOND invocation.
    """
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome, 1)
    first = views[0]
    _record("U1_first_invocation", outcome=outcome, **first)
    assert first["durable_goal_status"] in DURABLE_NON_SUCCESS, (
        f"{outcome}: after ONE invocation the goal is "
        f"{first['durable_goal_status']!r} with blockers "
        f"{first['goal_blockers']!r} while its only task is terminally "
        f"{first['task_statuses']!r}. A terminal task must not leave an "
        f"unexplained active goal (issue #79 §2 P1(c)).")
    assert first["goal_blockers"], (
        f"{outcome}: the goal is {first['durable_goal_status']!r} but carries NO "
        f"blocker, so an operator has nothing to resolve")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_repeated_invocations_add_no_rows_and_change_nothing(outcome, tmp_path):
    """U2 (P1c): invocations 2..N must add no task row and change no decision."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome)
    counts = [v["task_count"] for v in views]
    statuses = [v["durable_goal_status"] for v in views]
    _record("U2_repeated_invocations", outcome=outcome, task_counts=counts,
            goal_statuses=statuses,
            blockers=[v["goal_blockers"] for v in views])
    assert len(set(counts)) == 1, (
        f"{outcome}: repeated run_goal minted task rows {counts}. One durable "
        f"decision must not be re-litigated per invocation.")
    assert len(set(statuses)) == 1, (
        f"{outcome}: the durable goal status moved across invocations: {statuses}")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_terminal_state_survives_a_restart(outcome, tmp_path):
    """U3 (P1c): every invocation above is already restart-separated; this pins
    the durable row itself against a fresh engine."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome, 1)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps,
                                _policy_for(outcome))
    _record("U3_restart", outcome=outcome, invocation_1=views[0],
            durable_after_restart=durable)
    assert durable["goal_status"] in DURABLE_NON_SUCCESS, (
        f"{outcome}: after a restart the durable goal row is "
        f"{durable['goal_status']!r} with blockers {durable['goal_blockers']!r}, "
        f"although its task row is {durable['task_status']!r}")
    assert durable["goal_blockers"], (
        f"{outcome}: the restarted goal row carries no blocker")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_entry_path_does_not_change_the_durable_state(outcome, tmp_path):
    """U4 (round-5 N1): pre-planning then running, versus plainly running, must
    leave the same durable state.  The operator/CLI path is the plain one."""
    pre_root = tmp_path / "pre"
    plain_root = tmp_path / "plain"
    pre_root.mkdir(parents=True, exist_ok=True)
    plain_root.mkdir(parents=True, exist_ok=True)
    _, _, _, _, _, pre_views = _run_series(pre_root, outcome, 1)
    steps = _steps_for(outcome)
    sandbox = plain_root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / P.PRESENT).write_text("agent21 payload", encoding="utf-8")
    db = plain_root / "state.db"
    policy = _policy_for(outcome)
    with R5._reopen(db, sandbox, steps, policy) as engine:
        goal = engine.submit_goal(P.MIXED_GOAL)
        plain = R4._goal_view(engine, goal.id)
    _record("U4_entry_path", outcome=outcome, pre_planned=pre_views[0],
            plain_run_goal=plain)
    assert (pre_views[0]["durable_goal_status"], pre_views[0]["goal_blockers"]) == \
           (plain["durable_goal_status"], plain["goal_blockers"]), (
        f"{outcome}: the durable state depends on the ENTRY PATH - "
        f"pre-planned gives {pre_views[0]['durable_goal_status']!r} "
        f"{pre_views[0]['goal_blockers']!r}, plain run_goal gives "
        f"{plain['durable_goal_status']!r} {plain['goal_blockers']!r}")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_blocker_names_the_actual_cause(outcome, tmp_path):
    """U5 (P1e): a blocker must classify its cause.  An authorization refusal
    reported as ``work_skipped`` tells an operator to look in the wrong place."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome)
    blockers = [b for v in views for b in v["goal_blockers"]]
    expected = BLOCKER_CLASS[outcome]
    forbidden = MUST_NOT_LOOK_LIKE.get(outcome, ())
    _record("U5_blocker_classification", outcome=outcome, blockers=blockers,
            expected_tokens=expected, forbidden_tokens=forbidden)
    assert blockers, (
        f"{outcome}: no blocker was ever recorded in {len(views)} invocations, "
        f"so there is nothing to classify")
    joined = " ".join(str(b).lower() for b in blockers)
    assert any(token in joined for token in expected), (
        f"{outcome}: blockers {sorted(set(blockers))!r} do not name the cause; "
        f"expected one of {expected}")
    if forbidden:
        assert not any(token in joined for token in forbidden), (
            f"{outcome}: blockers {sorted(set(blockers))!r} present an "
            f"authorization refusal as skipped work ({forbidden}). Issue #79 "
            f"§2 P1(e) requires the causes to be distinguishable.")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_canonical_outcome_is_not_lost_in_the_goal_level_truth(outcome, tmp_path):
    """U6 (round-6 D8): the row already knows WHY the work failed; the
    goal-level truth must not throw that away.

    Measured at the frozen baseline, a policy-denied required read persists
    lifecycle status ``failed`` while the canonical ``StepOutcome`` derived from
    the durable ledger is ``denied`` - so the cause IS recorded.  The goal loop
    nevertheless emits no blocker at all, and where it does emit one it is
    derived from the lifecycle label, not from the canonical outcome.

    Also pins blocker stability: the same policy and the same sandbox must not
    produce a different goal-level story on a later invocation.
    """
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome)
    classifications = [tuple(v["first_task_steps"]) for v in views]
    outcomes_seen = [tuple(v["first_task_outcomes"]) for v in views]
    blockers = [tuple(v["goal_blockers"]) for v in views]
    canonical = [o for row in outcomes_seen for o in row if o]
    _record("U6_canonical_outcome_vs_goal_truth", outcome=outcome,
            persisted_step_statuses=classifications,
            persisted_step_outcomes=outcomes_seen,
            canonical_outcomes=sorted(set(canonical)), blockers=blockers)
    assert len(set(blockers)) == 1, (
        f"{outcome}: the goal-level blocker changed across invocations "
        f"{[list(b) for b in blockers]} although the policy, the plan and the "
        f"sandbox did not. The reported cause must not depend on which attempt "
        f"happened to be classified last.")
    if "denied" in canonical:
        joined = " ".join(str(b).lower() for b in blockers)
        assert any(token in joined for token in DENIAL_TOKENS), (
            f"{outcome}: the canonical outcome of the required step is DENIED "
            f"(persisted outcomes {outcomes_seen}) but the goal-level blockers "
            f"are {[list(b) for b in blockers]} - an authorization refusal is "
            f"invisible to an operator reading the goal.")


def test_r6_the_same_required_work_is_classified_identically_in_every_task(tmp_path):
    """U6b (round-6 D8, cross-task): Agent 6's own probe construction.

    ``scripts/probe_round5_goal_terminality.py`` (commit ``3fd5c037``) submits a
    natural-language goal to the REAL planner with every scope denied and its
    recorded evidence shows the required read classified ``failed`` in the task
    created by invocation 1 and ``skipped`` in the task created by invocation 2,
    with the goal blocker derived from the second.  This reproduces that exact
    construction and asserts the classification is the same in every task, so
    the reconciliation is machine-checked rather than prose.
    """
    from arion.bootstrap import build_engine
    sandbox = tmp_path / "repo"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("hello\n", encoding="utf-8")
    engine = build_engine(db_path=str(tmp_path / "arion.db"),
                          sandbox_root=str(sandbox),
                          policy=_scope_denial_policy())
    goal = engine.submit_goal("read README.md")
    rows = []
    try:
        for index in range(SERIES_CALLS):
            result = engine.run_goal(goal.id)
            history = engine.goal_manager.task_history(goal.id)
            rows.append({
                "invocation": index + 1,
                "returned": result.status.value,
                "durable": engine.goal_manager.get_goal(goal.id).status.value,
                "blockers": [b.get("type") or b.get("key")
                             for b in (result.blockers or [])],
                "tasks": len(history),
                "task_statuses": [t.status.value for t in history],
                "step_statuses": [[s.status.value for s in t.steps]
                                  for t in history],
                "step_outcomes": [[getattr(s, "outcome", None) for s in t.steps]
                                  for t in history],
            })
    finally:
        engine.shutdown()
    per_task = [s[0] for r in rows for s in r["step_statuses"] if s]
    _record("U6b_agent6_probe_construction", rows=rows,
            first_step_status_per_task=per_task)
    assert len(set(per_task)) <= 1, (
        f"the same required read under an unchanged all-denied policy is "
        f"classified differently in different tasks: {per_task}. The goal-level "
        f"blocker is then derived from whichever task was created last "
        f"({[r['blockers'] for r in rows]}), not from the first attempt.")
    assert rows[0]["durable"] in DURABLE_NON_SUCCESS and rows[0]["blockers"], (
        f"invocation 1 left the goal {rows[0]['durable']!r} with blockers "
        f"{rows[0]['blockers']!r} although its only task is terminally "
        f"{rows[0]['task_statuses']!r} (issue #79 §2 P1(c))")


@pytest.mark.parametrize("spelling", SPELLINGS)
@pytest.mark.parametrize("case", OPTIONAL_CASES)
def test_r6_optional_unsuccess_never_erases_verified_required_success(
        spelling, case, tmp_path):
    """U7 (P1b, positive control required by issue #79 §2): verified required
    success must survive an unsuccessful OPTIONAL step, in both spellings."""
    steps = R5._mixed_steps(spelling, case)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    with R5._reopen(db, sandbox, steps) as engine:
        engine.run_goal(goal_id)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("U7_optional_unsuccess", spelling=spelling, case=case, **durable)
    assert durable["task_status"] == "completed", (
        f"{spelling}/{case}: an optional step's {case} erased verified required "
        f"success - task {durable['task_status']!r}, steps "
        f"{durable['step_statuses']!r}")
    assert durable["goal_status"] == "completed", (
        f"{spelling}/{case}: goal {durable['goal_status']!r} with blockers "
        f"{durable['goal_blockers']!r}")


@pytest.mark.parametrize("spelling", SPELLINGS)
@pytest.mark.parametrize("case", OPTIONAL_CASES)
def test_r6_optional_unsuccess_never_blocks_a_satisfied_goal(spelling, case, tmp_path):
    """U8: the negative control against over-blocking.  Issue #79 §2 forbids
    solving this by "simply setting all goals to blocked"."""
    steps = R5._mixed_steps(spelling, case)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    seen = []
    for _ in range(SERIES_CALLS):
        with R5._reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)
            goal = engine.goal_manager.get_goal(goal_id)
            seen.append((goal.status_value,
                         [b.get("key") or b.get("type")
                          for b in (goal.blockers or [])]))
    _record("U8_no_over_blocking", spelling=spelling, case=case, series=seen)
    blocked = [s for s in seen if s[0] == "blocked"]
    assert not blocked, (
        f"{spelling}/{case}: a goal whose required work was verified became "
        f"BLOCKED {blocked} because an OPTIONAL step was unsuccessful. Issue "
        f"#79 §2 forbids solving the terminality defect by over-blocking.")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r6_a_refused_plan_preserves_every_planned_step(spelling, tmp_path):
    """U9 (P1d): refusing a plan must not erase it.  Round-5 N2."""
    steps = R5._all_optional_steps(spelling)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    with R5._reopen(db, sandbox, steps) as engine:
        engine.run_goal(goal_id)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("U9_refused_plan_preservation", spelling=spelling,
            planned=len(steps), **durable)
    assert durable["step_count"] == len(steps), (
        f"{spelling}: the plan declared {len(steps)} steps and the task row "
        f"persists {durable['step_count']}. A refusal that erases the refused "
        f"plan leaves no durable record of what was refused (issue #79 §2 "
        f"P1(d)).")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r6_an_all_optional_plan_whose_steps_succeed_is_never_completed(
        spelling, tmp_path):
    """U10 (P0, NEW in round 6): a plan that declares NO required work must
    never be reported completed - not even when every step succeeds.

    Round 5 probed the all-optional plan with an UNSUCCESSFUL tail step and so
    never reached this cell.  With two steps that both execute and verify, the
    ``required=False`` spelling is reported COMPLETED at the frozen baseline.
    """
    steps = _all_optional_success_steps(spelling)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    with R5._reopen(db, sandbox, steps) as engine:
        view = R4._goal_view(engine, goal_id)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("U10_all_optional_success", spelling=spelling, planned=len(steps),
            goal_view=view, **durable)
    assert durable["task_status"] != "completed", (
        f"{spelling}: a plan whose every step is declared optional was reported "
        f"COMPLETED (task {durable['task_status']!r}, goal "
        f"{durable['goal_status']!r}, steps {durable['step_statuses']!r}, events "
        f"{durable['event_kinds']!r}). P0: 'nothing was required' is not "
        f"evidence that anything was accomplished.")
    assert durable["goal_status"] != "completed", (
        f"{spelling}: the GOAL is reported completed for a plan with no "
        f"required work")
    assert "task.completed" not in durable["event_kinds"], (
        f"{spelling}: a task.completed event was emitted for a plan with no "
        f"required work")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r6_a_refused_all_optional_plan_is_terminal(spelling, tmp_path):
    """U11: the refusal path must itself be terminal.  At the baseline the
    ``optional=True`` spelling refuses correctly but then leaves the goal
    ``active`` with zero blockers and mints a new empty task per invocation."""
    steps = R5._all_optional_steps(spelling)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    views = []
    for index in range(SERIES_CALLS):
        with R5._reopen(db, sandbox, steps) as engine:
            view = R4._goal_view(engine, goal_id)
            view["invocation"] = index + 1
            views.append(view)
    _record("U11_refusal_terminality", spelling=spelling,
            task_counts=[v["task_count"] for v in views],
            goal_statuses=[v["durable_goal_status"] for v in views],
            blockers=[v["goal_blockers"] for v in views])
    assert views[0]["durable_goal_status"] in DURABLE_NON_SUCCESS, (
        f"{spelling}: after refusing the plan the goal is "
        f"{views[0]['durable_goal_status']!r} with blockers "
        f"{views[0]['goal_blockers']!r} - a refusal is a decision, not an "
        f"open-ended state")
    counts = [v["task_count"] for v in views]
    assert len(set(counts)) == 1, (
        f"{spelling}: refusing the same plan repeatedly minted task rows "
        f"{counts}")


@pytest.mark.parametrize("outcome", TERMINAL_ENGINE_OUTCOMES)
def test_r6_the_progress_snapshot_is_concordant_with_the_rows(outcome, tmp_path):
    """U12 (P1f, round-5 N4): the persisted progress snapshot must not
    contradict the rows it summarizes."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, outcome, 1)
    with R5._reopen(db, sandbox, steps, _policy_for(outcome)) as engine:
        goal = engine.goal_manager.get_goal(goal_id)
        meta = dict(getattr(goal, "progress_metadata", None) or {})
        tasks = engine.goal_manager.task_history(goal_id)
        row_statuses = [t.status.value for t in tasks]
        row_status = goal.status_value if goal is not None else None
    _record("U12_progress_snapshot", outcome=outcome, snapshot=meta,
            goal_row_status=row_status, task_row_statuses=row_statuses)
    if not meta:
        return  # nothing persisted to contradict; recorded above
    assert meta.get("status") in (None, row_status), (
        f"{outcome}: the persisted snapshot says status={meta.get('status')!r} "
        f"while the goal row says {row_status!r}")
    failed = sum(1 for s in row_statuses if s == "failed")
    if "failed" in meta:
        assert meta["failed"] == failed, (
            f"{outcome}: the snapshot reports failed={meta['failed']} while the "
            f"task rows are {row_statuses}")


# ==========================================================================
# GROUP V - positive controls that must stay green on any accepted SHA
# ==========================================================================


def test_r6_control_verified_required_success_completes_the_goal(tmp_path):
    """V1: the control issue #79 §2 names explicitly."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, "success", 1)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("V1_verified_required_success", **durable, goal_view=views[0])
    assert durable["task_status"] == "completed", durable
    assert durable["goal_status"] == "completed", durable
    assert durable["step_statuses"] == ["succeeded"], durable
    assert "task.completed" in durable["event_kinds"], durable


@pytest.mark.parametrize("outcome", sorted(P.AGREEMENT_SCENARIOS))
def test_r6_control_every_planned_step_is_preserved(outcome, tmp_path):
    """V2: for all seven standard outcome classes the task row keeps every
    planned step (this held at the baseline and must keep holding)."""
    steps = P.AGREEMENT_SCENARIOS[outcome]()
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    with R5._reopen(db, sandbox, steps) as engine:
        engine.run_goal(goal_id)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("V2_step_preservation", outcome=outcome, planned=len(steps),
            persisted=durable["step_count"],
            resources=durable["step_resources"])
    assert durable["step_count"] == len(steps), (
        f"{outcome}: planned {len(steps)} steps, persisted "
        f"{durable['step_count']}")


def test_r6_control_a_legacy_record_without_flags_rehydrates_as_required():
    """V3: fail closed on history - a stored plan with no optionality flag is
    required work."""
    step = PlanStep.from_dict(_base_record())
    assert step_is_required(step) and _models_required(step), (
        "a legacy record with no optionality flags was treated as optional")
    _record("V3_legacy_default", required=step.required, optional=step.optional)


def test_r6_control_cancellation_is_terminal_and_stable(tmp_path):
    """V4: cancellation stays cancelled across restarts and repeated calls."""
    db, sandbox, goal_id, task_id, steps, _ = _run_series(tmp_path, "failure", 1)
    with R5._reopen(db, sandbox, steps) as engine:
        engine.goal_manager.cancel(goal_id, "agent21 round-6 control")
    seen = []
    for _ in range(3):
        with R5._reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)
            seen.append(engine.goal_manager.get_goal(goal_id).status_value)
    _record("V4_cancellation", statuses=seen)
    assert seen == ["cancelled"] * 3, seen


def test_r6_control_repeated_invocations_over_success_add_nothing(tmp_path):
    """V5: idempotence on the happy path."""
    db, sandbox, goal_id, task_id, steps, views = _run_series(tmp_path, "success")
    counts = [v["task_count"] for v in views]
    statuses = [v["durable_goal_status"] for v in views]
    _record("V5_success_idempotence", task_counts=counts, statuses=statuses)
    assert counts == [1] * len(counts), counts
    assert set(statuses) == {"completed"}, statuses


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r6_control_an_all_optional_plan_with_unsuccessful_steps_is_refused(
        spelling, tmp_path):
    """V6: the P0 refusal itself held at the baseline and must keep holding."""
    steps = R5._all_optional_steps(spelling)
    db, sandbox, goal_id, task_id = R5._scenario_steps(tmp_path, steps)
    with R5._reopen(db, sandbox, steps) as engine:
        engine.run_goal(goal_id)
    durable = R5._durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("V6_all_optional_refusal", spelling=spelling, **durable)
    assert durable["goal_status"] != "completed", durable
    assert durable["task_status"] != "completed", durable

"""F01: unsupported deterministic intents must be REFUSED (issue #22).

The deterministic planner has templates for inspection (filesystem.read
list/read), git history (git.log) and URL fetch (http.get) only.  Its
fallback used to match any filename-looking token and plan a READ of it, so
"rename source.txt to target.txt" completed as a read of source.txt with the
rename never performed - an unsupported task silently converted into a
successful one.

These tests pin the refusal (and the positive controls that must keep
planning).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.intelligence.planner import DeterministicPlanner, unsupported_intent
from arion.capabilities.registry import CapabilityRegistry
from arion.capabilities.filesystem import FilesystemReadCapability

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)


def _registry(tmp_path):
    (tmp_path / "sandbox").mkdir(exist_ok=True)
    reg = CapabilityRegistry()
    reg.register(FilesystemReadCapability(tmp_path / "sandbox"))
    return reg


@pytest.mark.parametrize("goal", [
    "rename source.txt to target.txt",
    "move source.txt into archive/",
    "delete old.txt",
    "remove the file notes.txt",
    "copy a.txt to b.txt",
    "write notes.txt",
    "append to journal.txt",
    "create report.md",
    "chmod 600 secret.txt",
    "run tests/test_x.py",
    "send the report to ops",
    "please rename source.txt to target.txt",
    "fetch https://example.invalid/x and delete it",
    "I want you to rename a.txt to b.txt",
    "the file should be deleted",
    "do not delete notes.txt",
    "copying a.txt to b.txt",
    "can you delete old.txt",
    "could you move a.txt to b.txt",
    "after you read notes.txt, delete it",
    "a.txt was renamed to b.txt",
    "read notes.txt, delete it",
])
def test_unsupported_intents_are_refused_by_the_planner(tmp_path, goal):
    planner = DeterministicPlanner()
    with pytest.raises(ValueError, match="not decomposable by DeterministicPlanner"):
        planner.plan(goal, "task-1", _registry(tmp_path))


def test_refusal_names_the_effect(tmp_path):
    planner = DeterministicPlanner()
    with pytest.raises(ValueError, match="'rename' effect"):
        planner.plan("rename source.txt to target.txt", "task-1", _registry(tmp_path))


@pytest.mark.parametrize("goal", [
    "read notes.txt",
    "notes.txt",
    "what is in docs/design.md",
    "summarize this repository",
    "explore the repository",
    "inspect this repository",
    "read post-processing.md",
    "show the change log in docs/CHANGELOG.md",
    "list the updates in docs/updates.md",
])
def test_inspection_goals_still_plan(tmp_path, goal):
    planner = DeterministicPlanner()
    steps = planner.plan(goal, "task-1", _registry(tmp_path))
    assert steps
    assert all(s.capability == "filesystem.read" for s in steps)


def test_read_shaped_git_goal_is_not_treated_as_a_mutation(tmp_path):
    """'merge'/'commit' name the thing being inspected in a read-shaped git
    goal; that is not a request to perform the effect."""
    assert unsupported_intent("show the last merge commit") is None
    assert unsupported_intent("merge branch feature into main") == "merge"


def test_path_tokens_are_not_classified_as_intents():
    assert unsupported_intent("read post-processing.md") is None
    assert unsupported_intent("read https://example.invalid/delete") is None
    assert unsupported_intent("delete https://example.invalid/x") == "delete"


def test_verbs_used_as_nouns_do_not_refuse_an_inspection_goal():
    """The classifier reads a verb as a REQUEST only in imperative position
    (first word, or after a request trigger)."""
    assert unsupported_intent("show the change log in docs/CHANGELOG.md") is None
    assert unsupported_intent("list the updates in docs/updates.md") is None
    assert unsupported_intent("show the latest import report") is None
    # the same verbs in imperative position are refused
    assert unsupported_intent("change the log") == "change"
    assert unsupported_intent("update docs/updates.md") == "update"
    assert unsupported_intent("import the report") == "import"


def test_descriptive_passives_and_questions_are_not_requests():
    """A passive verb in a sentence that already contains a read-intent word
    describes a past event; "you" only introduces a request after a modal."""
    assert unsupported_intent("what has been changed in notes.txt") is None
    assert unsupported_intent("which files were deleted") is None
    assert unsupported_intent("tell me which files were renamed") is None
    assert unsupported_intent("what did you send") is None
    assert unsupported_intent("show the files that were deleted") is None
    # a clause-initial PARTICIPLE is a modifier, a clause-initial BASE FORM is
    # a second imperative
    assert unsupported_intent("summarize the report, updated last week") is None
    assert unsupported_intent("show the latest commit, merged yesterday") is None
    assert unsupported_intent("read notes.txt, delete it") == "delete"
    assert unsupported_intent("after you read notes.txt, delete it") == "delete"
    # the same constructions as requests are refused
    assert unsupported_intent("a.txt was renamed to b.txt") == "rename"
    assert unsupported_intent("can you delete old.txt") == "delete"
    assert unsupported_intent("after you read notes.txt, delete it") == "delete"


def test_inflected_forms_are_recognised():
    assert unsupported_intent("renaming a.txt") == "rename"
    assert unsupported_intent("a.txt was moved") == "move"
    assert unsupported_intent("copying a.txt to b.txt") == "copy"
    assert unsupported_intent("copied a.txt to b.txt") == "copy"
    assert unsupported_intent("the file should be deleted") == "delete"


def test_engine_does_not_complete_a_rename_goal(tmp_path):
    """End-to-end: the goal must not complete, nothing may be read, and the
    filesystem must be untouched."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "source.txt").write_text("keep me", encoding="utf-8")
    engine = build_engine(
        tmp_path / "arion.db", sandbox, model_config=OFFLINE_MODEL_CONFIG,
    )
    try:
        goal = engine.submit_goal("rename source.txt to target.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert "planning failed" in (task.error or "")
        assert "not decomposable" in (task.error or "")
        assert task.steps == []
        assert (sandbox / "source.txt").read_text(encoding="utf-8") == "keep me"
        assert not (sandbox / "target.txt").exists()
        executed = [e for e in engine.storage.list_events(task.id)
                    if e.kind == "capability.executed"]
        assert executed == []
    finally:
        engine.close()


def test_http_and_git_goals_are_unaffected(tmp_path):
    """Positive control for the branches that run BEFORE the fallback."""
    planner = DeterministicPlanner()
    reg = _registry(tmp_path)
    # no http.get / git.log registered: refused, NOT downgraded to a read of a
    # token in the text
    with pytest.raises(ValueError, match="'http.get' is not registered"):
        planner.plan("fetch https://example.invalid/data", "t", reg)
    with pytest.raises(ValueError, match="'git.log' is not registered"):
        planner.plan("show git history of README.md", "t", reg)
    # with the capabilities present the plans are produced as before
    from arion.capabilities.git import GitLogCapability
    from arion.capabilities.http import FakeTransport, HttpGetCapability
    reg.register(GitLogCapability(tmp_path / "sandbox"))
    reg.register(HttpGetCapability(transport=FakeTransport({})))
    http_steps = planner.plan("fetch https://example.invalid/data", "t", reg)
    assert [s.capability for s in http_steps] == ["http.get"]
    git_steps = planner.plan("show git history for .", "t", reg)
    assert [s.capability for s in git_steps] == ["git.log", "git.log"]

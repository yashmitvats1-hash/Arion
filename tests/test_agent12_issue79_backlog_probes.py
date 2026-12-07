"""Post-gate collaboration probes; never evidence about the release spine.

The pinned collaboration tree is isolated from the frozen candidate. These
probes exercise only its critic and in-memory evidence ledger. In particular,
P0 replay across actual restarts and the HTTP engine's durable sinks are NOT
exercised here. Controls are ordinary tests, not nested in expected failures.
"""
from pathlib import Path

import pytest
import arion.collaboration as collab_pkg
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.collaboration.evidence import EvidenceLedger, EvidenceTrustTier, _KernelEvidenceAuthority
from arion.collaboration.protocol import AgentRole, DelegatedIdentity, PlanProposal
from arion.collaboration.verification import DeterministicAdversarialCritic
from arion.orchestration.authz import Actor
from arion.state.models import PlanStep, VerificationPolicy


def critic_codes(*, explicit_unsafe: bool) -> set[str]:
    kwargs = {"retry_safe": False, "idempotent": False} if explicit_unsafe else {}

    class AppendFixture:
        name = "filesystem.append_fixture"
        description = "test fixture"
        actions = [ActionSpec(
            name="append", description="append", required_scope="filesystem:write",
            param_schema={"path": {"type": "string", "required": True}},
            risk="high", side_effects="mutating", reversible=False,
            resource_kind="filesystem:path", resource_param="path", **kwargs,
        )]

        def execute(self, action, params):
            return {"appended": True}

    registry = CapabilityRegistry()
    registry.register(AppendFixture())
    step = PlanStep(index=0, intent="append", capability=AppendFixture.name,
                    action="append", scope="filesystem:write", params={"path": "notes.txt"},
                    verification=VerificationPolicy(policy="non_empty", args={}), max_attempts=3)
    proposal = PlanProposal("p", "s", "ag1", "fixture", (step,), "append", 0.9)
    identity = DelegatedIdentity(actor=Actor.agent("ag1"), role=AgentRole.PLANNER_SPECIALIST,
                                 agent_id="ag1", model_family="fixture",
                                 allowed_scopes=frozenset({"filesystem:write"}))
    return {i.code for i in DeterministicAdversarialCritic().critique(
        goal_description="Append to notes.txt", proposal=proposal,
        proposer_identity=identity, registry=registry).issues}


def test_p12_no_live_collaboration_spine_references():
    forbidden = {"CollaborationOrchestrator", "LiveSwarmRunner", "AutonomousAgentLoop", "MultiAgentDaemon"}
    assert forbidden.isdisjoint(getattr(collab_pkg, "__all__", ()))
    root = Path(__file__).resolve().parents[1] / "arion"
    files = [p for p in root.rglob("*.py") if "collaboration" not in p.parts]
    assert len(files) >= 40
    for path in files:
        assert "arion.collaboration" not in path.read_text(encoding="utf-8"), str(path)


def test_p13_explicitly_unsafe_mutation_is_flagged():
    assert "NON_IDEMPOTENT_RETRY_HAZARD" in critic_codes(explicit_unsafe=True)


def test_p14_ledger_preserves_benign_data():
    authority = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(authority)
    rec = ledger.mint_from_capability(authority, goal_id="control", capability="filesystem.read",
        action="read", source_uri="filesystem:notes.txt", independence_group="filesystem",
        trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
        observation={"content": "hello world"}, captured_at_ms=100)
    assert rec.observation_summary == {"content": "hello world"}


@pytest.mark.xfail(strict=True, raises=AssertionError,
    reason="F-COL-15: critic uses resolved retry_safe and accepts omitted declaration")
def test_x15_omitted_retry_declaration_must_be_flagged():
    codes = critic_codes(explicit_unsafe=False)
    assert "NON_IDEMPOTENT_RETRY_HAZARD" in codes, f"critic issue codes: {sorted(codes)}"


@pytest.mark.xfail(strict=True, raises=AssertionError,
    reason="F-COL-16: collaboration evidence ledger stores unredacted URL fields")
def test_x16_ledger_should_not_retain_url_credentials():
    authority = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(authority)
    rec = ledger.mint_from_capability(authority, goal_id="test", capability="http.get",
        action="get", source_uri="https://userpass@allowed.example.invalid/start?receipt=RECEIPTSECRET123#frag",
        independence_group="http", trust_tier=EvidenceTrustTier.EXTERNAL_UNTRUSTED,
        observation={"status": 200, "url": "https://allowed.example.invalid/data?receipt=RECEIPTSECRET123#frag"},
        captured_at_ms=100)
    serialized = repr(rec.to_dict())
    leaked = [s for s in ("userpass", "RECEIPTSECRET123", "#frag") if s in serialized]
    assert not leaked, f"synthetic credential components retained: {leaked}"

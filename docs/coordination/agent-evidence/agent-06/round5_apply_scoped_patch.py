"""Round 5 remediation (scoped): declaration-aware retry gates for mutations.

Variant P2 - the smallest change that closes the reproduced defect:
  * a MUTATING action may be repeated / treated as definitely-not-applied only
    when retry_safe=True AND idempotent=True were both EXPLICITLY declared;
  * non-mutating behaviour is byte-identical to 5c505a4;
  * the approval fingerprint binds idempotent / retry_safe / reversible;
  * to_dict exposes the *_declared provenance flags.

Usage: python3 apply_r5_scoped.py <worktree>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(path, pairs):
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, (path, n, old[:90])
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print("patched", path)


patch("arion/capabilities/registry.py", [
    # --- AC-1: one predicate for "may this action be repeated automatically?"
    (
        "def is_mutating(spec: ActionSpec) -> bool:\n",
        "def is_declared_retry_safe(spec: Any) -> bool:\n"
        '    """Whether an action\'s author EXPLICITLY authorised automatic repetition.\n'
        "\n"
        "    Round 5 (Fresh-11, reproduced on 5c505a4): the retry / in-doubt\n"
        "    decisions in the engine read the RESOLVED ``spec.retry_safe``, which\n"
        "    stays permissive when the author omitted it, so a mutation nobody\n"
        "    declared retry-safe was retried mid-run and its effect duplicated.\n"
        "    An automatic retry re-dispatches the same external invocation, so it\n"
        "    needs explicit evidence: ``retry_safe=True`` AND ``idempotent=True``,\n"
        "    both declared. Omitted is unknown, and unknown work is journaled\n"
        "    before dispatch, never repeated, and fenced as in-doubt when it fails.\n"
        '    """\n'
        "    return bool(\n"
        '        getattr(spec, "retry_safe_declared", False)\n'
        '        and getattr(spec, "retry_safe", False) is True\n'
        '        and getattr(spec, "idempotent_declared", False)\n'
        '        and getattr(spec, "idempotent", False) is True\n'
        "    )\n"
        "\n"
        "\n"
        "def is_mutating(spec: ActionSpec) -> bool:\n",
    ),
    # --- AC-5: expose declaration provenance in the catalog ---------------
    (
        '            "side_effects": self.side_effects,\n'
        '            "reversible": self.reversible,\n'
        '            "idempotent": self.idempotent,\n'
        '            "retry_safe": self.retry_safe,\n'
        '            "resource_kind": self.resource_kind,\n',
        '            "side_effects": self.side_effects,\n'
        '            "reversible": self.reversible,\n'
        '            "idempotent": self.idempotent,\n'
        '            "retry_safe": self.retry_safe,\n'
        '            # Round 5: the resolved values above may come from a default;\n'
        '            # these say whether the author actually declared them.\n'
        '            "side_effects_declared": self.side_effects_declared,\n'
        '            "idempotent_declared": self.idempotent_declared,\n'
        '            "retry_safe_declared": self.retry_safe_declared,\n'
        '            "resource_kind": self.resource_kind,\n',
    ),
])

patch("arion/orchestration/engine.py", [
    (
        "    is_mutating,\n"
        "    resolve_verification_policy,\n"
        ")\n",
        "    is_declared_retry_safe,\n"
        "    is_mutating,\n"
        "    resolve_verification_policy,\n"
        ")\n",
    ),
    (
        "        unverifiable = False\n"
        "        while step.attempts < step.max_attempts:\n",
        "        unverifiable = False\n"
        "        # Round 5 (Fresh-11, reproduced on 5c505a4): every retry / in-doubt\n"
        "        # decision below used the RESOLVED spec.retry_safe, which is\n"
        "        # permissive when the author omitted it - so a mutation nobody\n"
        "        # declared retry-safe was retried and its effect duplicated. A\n"
        "        # MUTATION may now be repeated, or treated as definitely not\n"
        "        # applied, only when retry_safe=True AND idempotent=True were both\n"
        "        # explicitly declared; otherwise it is journaled before dispatch\n"
        "        # and fenced as in-doubt when it fails. Non-mutating actions are\n"
        "        # unchanged.\n"
        "        retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)\n"
        "        while step.attempts < step.max_attempts:\n",
    ),
    (
        "            if mutating and not spec.retry_safe:\n"
        "                # Issue #23 / F10: durably journal the mutation intent BEFORE\n",
        "            if mutating and not retry_ok:\n"
        "                # Issue #23 / F10: durably journal the mutation intent BEFORE\n",
    ),
    (
        "                # retry only if the action is metadata-marked retry-safe\n"
        "                if step.attempts >= step.max_attempts or not spec.retry_safe:\n",
        "                # retry only if the action may be repeated automatically\n"
        "                # (a mutation: only on an explicit retry_safe + idempotent\n"
        "                # declaration)\n"
        "                if step.attempts >= step.max_attempts or not retry_ok:\n",
    ),
    (
        "                in_doubt = mutating and not spec.retry_safe\n"
        "                step.status = (StepStatus.IN_DOUBT if in_doubt\n",
        "                in_doubt = mutating and not retry_ok\n"
        "                step.status = (StepStatus.IN_DOUBT if in_doubt\n",
    ),
    (
        "                    if not spec.retry_safe:\n"
        "                        self._record_recovery_required(task, step, spec, step.error)\n",
        "                    if not retry_ok:\n"
        "                        self._record_recovery_required(task, step, spec, step.error)\n",
    ),
    (
        "            if step.attempts < step.max_attempts and spec.retry_safe:\n",
        "            if step.attempts < step.max_attempts and retry_ok:\n",
    ),
    (
        "            in_doubt = mutating and not spec.retry_safe\n"
        "            step.status = (StepStatus.IN_DOUBT if in_doubt else StepStatus.FAILED)\n",
        "            in_doubt = mutating and not retry_ok\n"
        "            step.status = (StepStatus.IN_DOUBT if in_doubt else StepStatus.FAILED)\n",
    ),
    (
        "        if mutating and not spec.retry_safe and exec_error is not None:\n",
        "        if mutating and not retry_ok and exec_error is not None:\n",
    ),
    (
        "        recovery_needed = mutating and not spec.retry_safe and (exec_error is not None or verify_failed)\n",
        "        recovery_needed = mutating and not retry_ok and (exec_error is not None or verify_failed)\n",
    ),
    # --- AC-3: the approval fingerprint binds the retry declarations -------
    (
        '            "side_effects": request.side_effects,\n'
        '            "resource_kind": request.resource_kind,\n'
        "        }\n"
        "        srp: list[str] = []\n"
        "        try:\n"
        "            spec = self.registry.action_spec(request.capability, request.action)\n"
        "            if spec is not None:\n"
        "                srp = list(getattr(spec, \"security_relevant_params\", []) or [])\n"
        "        except Exception:\n"
        "            srp = []\n",
        '            "side_effects": request.side_effects,\n'
        '            "resource_kind": request.resource_kind,\n'
        "            # Round 5 (Fresh-11 / Fresh-03 F03-02): an approval is bound to\n"
        "            # the retry declarations too, so withdrawing or flipping one\n"
        "            # invalidates a stored approval instead of silently surviving.\n"
        '            "idempotent": getattr(request, "idempotent", None),\n'
        '            "retry_safe": getattr(request, "retry_safe", None),\n'
        "        }\n"
        "        srp: list[str] = []\n"
        "        reversible: bool | None = None\n"
        "        try:\n"
        "            spec = self.registry.action_spec(request.capability, request.action)\n"
        "            if spec is not None:\n"
        "                srp = list(getattr(spec, \"security_relevant_params\", []) or [])\n"
        "                value = getattr(spec, \"reversible\", None)\n"
        "                reversible = value if isinstance(value, bool) else None\n"
        "        except Exception:\n"
        "            srp = []\n"
        '        fp["reversible"] = reversible\n',
    ),
])
print("done")

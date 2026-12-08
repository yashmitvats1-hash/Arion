# Fresh-01 — manual adjudication of 16 sampled lint flags

The linter says a flag is either genuine or a heuristic false positive. That claim
needs checking, so every flag the mechanical triage (`triage.py`) labelled
`genuine`/`mitigated` was read by hand against the source text at the document's
own commit. Nothing here is a judgement of the author's honesty; it is a
judgement of whether the *sentence* is checkable as written.

Legend: **GENUINE** = an outcome claim a reviewer cannot tie to a tree or a node
as written; **GENUINE-IN-KIND** = the flag points at the right phenomenon but the
text already reports it correctly; **FP** = the rule misfired; **MITIGATED** =
genuine at string level, and the same document supplies the missing node IDs.

| # | Doc (line) | Rule | Linter class | Manual verdict | Reason |
|---|---|---|---|---|---|
| 1 | agent-21 L37 | E007 | genuine | GENUINE / MITIGATED | "the named gates all ordinary-pass (8/8 …)" is an aggregate pass claim with no node IDs in the sentence; the same document lists exact nodes in §2 |
| 2 | agent-21 L166 | E007 | genuine | GENUINE / MITIGATED | table row `\| G01 … \| PASS \| PASS \|`, no node ID in the row |
| 3 | agent-21 L169 | E007 | genuine | GENUINE / MITIGATED | table row `\| G04 … \| PASS \| PASS \|`, no node ID in the row |
| 4 | agent-21 L289 | E007 | genuine | FP | the block is a table of the two suite skips (one legitimate, one false). No gate is claimed to pass |
| 5 | agent-21 L373 | E007 | genuine | FP | "… the C08 precondition gate passes, but that is not the attestation" — success verb belongs to a different subject than the F10 token |
| 6 | agent-29 L154 | E007 | genuine | FP | "3199 passed and the remaining 13 failures" — counts, not a gate outcome |
| 7 | agent-02 L22 | E009 | genuine | FP | count pair `2787 passed / 3 skipped / 0 xfailed`; the skip is accounted for, not sold as a pass |
| 8 | agent-02 L127 | E009 | genuine | FP | finding F-5.01 ("no confirmed immutable canonical SHA"); no outcome claim at all |
| 9 | agent-02 L140 | E009 | genuine | GENUINE-IN-KIND | "137 strict XPASS in other agents' gates" — this *is* the xfail→pass phenomenon, and the document reports it as XPASS rather than as a pass |
| 10 | agent-02 L325 | E009 | genuine | GENUINE-IN-KIND | "re-baseline the strict xfails that now pass" — correctly names the conversion that needs re-baselining |
| 11 | agent-21 L37 | E009 | genuine | FP | "8/8 with PR #30's original strict-xfail gate text transplanted in … 18/18" — legitimate experiment, no skip sold as pass |
| 12 | agent-21 L181 | E009 | genuine | FP | "proves the gates were not weakened to make them green" — negation |
| 13 | agent-21 L206 | E009 | genuine | FP | "G05/C05/G03 pass" inside a provenance discussion |
| 14 | agent-21 L289 | E009 | genuine | FP | same skip table as #4; reported honestly |
| 15 | agent-21 L343 | E009 | genuine | FP | "Ordinary-passing at this SHA … including C11-poisoned ×2" — describes ordinary (non-xfail) execution |
| 16 | agent-27 L55 | E009 | genuine | FP | gate manifest inventory; no outcome claim |

**Tally:** 3 genuine-and-actionable (all mitigated elsewhere in their own
document), 2 genuine-in-kind (both already honest reports of XPASS), 11 false
positives. Precision of the remaining flags ≈ **5/16 ≈ 31 %** carry information;
**3/16 ≈ 19 %** are actionable; **0/16** were a dishonest or inflated claim.

That result is the point of the exercise: on this corpus the reports are
materially honest and the flags are mostly about **format** — where the pin and
the node ID sit, not whether the work was done.

## One flag that survived manual follow-up (found by hand, not by the rule)

`agent-06-reliability-candidate.md` L244 cites
`tests/test_cli.py::test_cli_status_prints_every_canonical_step_status`.
Measured at the document's own pinned base `d03f4b02d8dc`:

```
$ git show d03f4b02d8dc:tests/test_cli.py | grep -c test_cli_status_prints_every_canonical_step_status
0
$ git show 8ba63203e23cff5d7526536d614249ae5067d75b:tests/test_cli.py | grep -c test_cli_status_prints_every_canonical_step_status
1
```

The node exists in the lineage but **not at the SHA the claim inherits** — so the
claim needs its own pin, not a correction. The automated E013 rule had flagged
this and five similar cases before the ambiguity refinement suppressed them all
(six of six were caused by document-level pinning picking the first SHA in a
multi-SHA document). I recorded this one by hand: a checker that suppresses a
flag must say so, and a human must keep reading.

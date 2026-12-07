import json, re
from pathlib import Path
tmp = Path("/tmp/r3"); ev = Path("/home/user/Arion/docs/agent_reports/evidence")
trees = [("main","77dad38","origin/main"),("mine","0b00b32","arena/851b650e-arion (PR #30)"),("a6","0ba6b8e","arena/37d122c8-arion (round 2.2)"),
         ("a6r3","baa315b","arena/37d122c8-arion (round 3, PR #31)"),("a3","0dae803","arena/b359d664-arion (round 2.2)"),
         ("a3r3","f10fda7","arena/b359d664-arion (round 3)"),("a10","f52539d","arena/b976ac2b-arion (round 2.2)"),
         ("a10r3","1b1f691","arena/b976ac2b-arion (round 3)"),
         ("a11","865a55c","arena/9ec54f5d-arion (round 2.2)"),("a11r3","39ade73","arena/9ec54f5d-arion (round 3, PR #29)"),
         ("a12","62a5355","arena/6e25153b-arion (round 2.2)"),("a12r3","0a4c9b4","arena/6e25153b-arion (round 3)"),
         ("a4","6a89076","arena/774aeba4-arion (round 2.2)"),("a4r3","127f475","arena/774aeba4-arion (round 3)"),
         ("a8","cbd98b0","arena/0078b87a-arion (round 3)"),("a9","0ffa517","arena/39a8d010-arion (round 3, PR #28)"),
         ("a22r3","5a2714b","arena/c1c7c4b5-arion (round 3)"),("a24","82b6673","arena/ab1896cc-arion (round 3)"),
         ("a27","5d0067f","arena/d5a28be7-arion (round 3)"),("a19","3b7fb57","arena/10181e62-arion (round 2.2 audit)")]
r2map = {k: v for k, v in json.load(open(tmp/"gate_matrix_all.json"))["gate_map"].items() if not v.startswith("R3-")}
r3map = {"test_g01_skipped_required_step_is_not_a_completed_task":"R3-G01","test_g02_not_run_step_yields_no_capability_claim":"R3-G02",
         "test_g03_error_text_is_not_authorization_evidence":"R3-G03","test_g04_skipped_required_work_reaches_a_terminal_goal_state":"R3-G04",
         "test_g05_episode_denial_provenance_requires_a_denial_event":"R3-G05","test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration":"R3-G06"}
short = {"R21-C03-optional-step":"C03","R21-C05-permission-belief-from-non-authorization-failure":"C05",
         "R21-C07-structural-verification-is-not-outcome-verification":"C07","R21-C11-legacy-poisoned-episode":"C11-legacy",
         "R21-C11-poisoned-belief":"C11-poisoned","R21-C12-stale-avoid-not-corrected":"C12","R22-C08-durable-in-flight-step-completes-task":"R22-C08"}
r2cols = ["C03","C05","C07","C11-legacy","C11-poisoned","C12","R22-C08"]
r3cols = ["R3-G01","R3-G02","R3-G03","R3-G04","R3-G05","R3-G06"]
def base(tid): return re.sub(r"\[.*\]$", "", tid)
def cell(ok): return "ok" if ok else "FAIL"
def parse(name):
    txt = (tmp/f"allgates-{name}.txt").read_text()
    failing = {}
    for line in txt.splitlines():
        m = re.match(r"^FAILED (\S+?)(?: - (.*))?$", line)
        if m: failing[m.group(1).split("::",1)[1]] = m.group(2) or ""
    blocks = {}
    for b in re.split(r"\n(?=_+ test_)", txt):
        m = re.match(r"_+ (test_[a-z0-9_]+(?:\[[^\]]*\])?) _+", b)
        if m: blocks[m.group(1)] = b
    out = {}
    for tid, summary in failing.items():
        b = blocks.get(tid, "")
        e = re.findall(r"^E\s+([A-Za-z_]+(?:Error|Exception)): ?(.*)$", b, re.M)
        if e: etype, msg = e[0]
        else:
            a = re.search(r"^E\s+(assert\b.*)$", b, re.M)
            f = re.search(r"^E\s+(Failed: .*)$", b, re.M)
            if a: etype, msg = "AssertionError", a.group(1)
            elif f: etype, msg = "Failed", f.group(1)
            else: etype, msg = ("AssertionError", summary) if "AssertionError" in summary else ("?", summary)
        out[tid] = (etype, (msg or summary).strip()[:200])
    return out
res = {}
for name, sha, _ref in trees:
    fails = parse(name)
    g3 = sorted({r3map[base(t)] for t in fails if base(t) in r3map})
    g2 = sorted({short[r2map[base(t)]] for t in fails if base(t) in r2map}, key=lambda x: (x.startswith("R22"), x))
    other = sorted({base(t) for t in fails if base(t) not in r2map and base(t) not in r3map})
    harness = {t: v for t, v in fails.items() if v[0] not in ("AssertionError",)}
    res[name] = {"sha": sha, "r3": g3, "r2": g2, "other": other, "harness": harness, "fails": fails}
json.dump(res, open(tmp/"allgates.json","w"), indent=1)
L = []; A = L.append
A("ARION ROUND 3 - COORDINATION GATE MATRIX (ROUND 3 GATES R3-G01..G06 AND ROUND 2 GATES ON EVERY ACTIVE HEAD)")
A("=" * 100)
A("Date (UTC): 2026-12-04   Author: Agent 1 (Arena lead implementer / delivery coordinator)")
A("Gate modules (identical files copied into every tree, no production file touched):")
A("    tests/test_round21_outcome_truth.py      Round 2.1 gates + cases")
A("    tests/test_round22_false_success_loop.py Round 2.2 gates + cases")
A("    tests/test_round3_coordination_gates.py  Round 3 gates R3-G01..R3-G06")
A("No CI exists in this repository: every number below is a LOCAL pytest run in the sandbox.")
A("")
A("Command, per tree <T> (a `git archive` of the commit):")
A("    cd <T> && PYTHONPATH=<T> python -m pytest tests/test_round21_outcome_truth.py \\")
A("        tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py \\")
A("        -ra --runxfail -p no:cacheprovider")
A("`--runxfail` runs the strict-xfail gates as ordinary tests: FAIL = the defect is present on that")
A("tree, ok = the gate holds there. Every failure in this matrix is an assertion failure; no gate")
A("died in its harness (0 non-assertion errors on all 20 trees).")
A("")
A("ROUND 3 GATES (FAIL = defect present)")
A("")
A(f"    {'tree':<8}{'sha':<9}" + "".join(f"{c[-3:]:<6}" for c in r3cols) + "  pytest")
for n, sha, ref in trees:
    r = res[n]
    tail = [l for l in (tmp/f"allgates-{n}.txt").read_text().splitlines() if re.search(r"\d+ (failed|passed)", l)][-1].strip()
    A(f"    {n:<8}{sha:<9}" + "".join(f"{cell(c not in r['r3']):<6}" for c in r3cols) + "  " + tail)
A("")
A("ROUND 2 GATES ON THE SAME HEADS (FAIL = defect present)")
A("")
A(f"    {'tree':<8}{'sha':<9}" + "".join(f"{c:<12}" for c in r2cols) + "other  held")
for n, sha, ref in trees:
    r = res[n]
    held = 13 - len(r["r2"]) - len(r["r3"])
    A(f"    {n:<8}{sha:<9}" + "".join(f"{cell(c not in r['r2']):<12}" for c in r2cols) + f"{len(r['other']):<7}{held}/13")
A("")
A("`other` = failing functions of the two Round 2 modules that are not registered gates (ordinary")
A("regression cases of the same harness). `held` = gates that hold out of the 13 (7 Round 2 + 6 Round 3).")
A("")
A("Tree identities:")
for n, sha, ref in trees: A(f"    {n:<8}{sha}  {ref}")
A("")
A("Gate definitions (Round 3):")
A("    R3-G01  A task whose only required step was SKIPPED must not be durably COMPLETED and must")
A("            emit no `task.completed` event (memory off).")
A("    R3-G02  After the R22-C08 concurrent crash there must be no belief or guidance of ANY polarity")
A("            about the capability that never ran. A legitimate re-execution must carry a real")
A("            result and `verification.passed`.")
A("    R3-G03  An upstream error whose text says \"not permitted\" must not become a denial outcome or")
A("            event, an episode `denied`, `defer` guidance or a permission belief.")
A("    R3-G04  Skipped required work must leave the goal in {blocked, failed, cancelled} and later")
A("            `run_goal` calls must add no tasks (no livelock).")
A("    R3-G05  `episode.verification[\"denied\"]` must be empty when no `permission.denied` /")
A("            `approval.denied` event exists.")
A("    R3-G06  An interrupted step may be re-dispatched only when its ActionSpec EXPLICITLY declares")
A("            retry-safe + idempotent + effect-free semantics. Undeclared is fenced (in doubt),")
A("            never replayed, and the task must not be reported completed.")
A("Gate definitions (Round 2): C03 optional step may be skipped without blocking and teaches")
A("nothing; C05 a non-authorization failure yields no permission belief; C07 structural verification")
A("is not outcome verification; C11-legacy a poisoned legacy episode yields no positive guidance;")
A("C11-poisoned a poisoned belief is not active; C12 a later success corrects an earlier avoid;")
A("R22-C08 a durable in-flight step does not complete the task.")
A("")
A("GATE-HARNESS DEFECTS FOUND AND FIXED IN THIS ROUND")
A("")
A("1. R21-C03 was a false green. The gate passed `optional=` to `PlanStep`, which raised `TypeError`")
A("   on EVERY tree, and a strict xfail counts a setup error as an expected failure. It now declares")
A("   optionality through whichever field the tree provides (`optional` or `required`) and fails with")
A("   an explicit contract assertion when the model can express neither. It holds on a6, a6r3, a3,")
A("   a3r3, a10, a10r3 and fails everywhere else.")
A("2. R3-G06 was unevaluable on four trees (its crash child waited for a sibling worker's save). It")
A("   now waits for its own durable `running` status and is evaluated on all 20 heads. Two failure")
A("   modes exist: replay (a6r3 applies the effect twice) and false success (main, PR#30, a11, a12,")
A("   a4, a8, a9, a22, a24, a27, a19 report the task COMPLETED while the step is `running`). a3, a3r3,")
A("   a10, a10r3 and a6 fence: the task fails and the capability is never called again.")
A("3. R21-C09 asserted the exact substring \"recovery required\" in a step's error text, so a3 and a10")
A("   failed it while satisfying the contract. It is now semantic: the step is terminal, not")
A("   successful, and its persisted outcome - where one exists - is `in_doubt`.")
A("4. `c07_unknown_verification_policy_fails_closed` asserted the event kind `verification.failed`;")
A("   a3 records `verification.unverifiable`. It now requires a verification-level failure event and")
A("   no `verification.passed`.")
A("5. `c10_conflicting_failed_attempts_never_become_success` flagged a negated phrase (\"do not treat")
A("   it as a stable prior success\") as a success claim. The phrase check is now negation-aware.")
A("")
A("Notes:")
A("    * a10r3 (1b1f691) and a12r3 (0a4c9b4) change NO production file relative to their round-2")
A("      heads (f52539d / 62a5355); a22r3, a4r3, a9, a24, a27 and a19 change no production")
A("      reliability code at all. Their rows are main's behaviour by construction and were re-run.")
A("    * PR #30 with the Round 3 module: `2651 passed, 3 skipped, 14 xfailed` in 239.16 s, exit 0")
A("      (10 Round 2 + 4 Round 3 strict xfails).")
A("    * No tree passes all thirteen gates. The best are a3/a3r3 (10/13), then a10/a10r3 (9/13) and")
A("      a6/a6r3 (8/13). PR #30 holds 2/13 and main 1/13.")
A("    * a3r3's remaining non-gate failures are real: seven are the R3-G04 livelock (c01 x2, c02 x2,")
A("      c05 replan, c14, c15) and two are `c06_http_500_valid_body_proposer_policy_is_overridden`")
A("      (a 500 with a valid body verifies as success when the proposer overrides the policy - PR #30's")
A("      F04 rule must win in the port).")
A("    * a6r3, a10 and main fail `c06_success_status_is_still_success`: `http_status_ok` is not an")
A("      accepted verification policy there, so a successful HTTP 200 fetch fails verification.")
A("")
A("Mechanism probes (scripts in docs/agent_reports/evidence/round3-probes/):")
A("    probe_g06.py     a3r3: task failed, step 1 stays `running` / outcome `not_run`, capability never")
A("                     called again; a10: task failed, no replay; a6r3: effect applied TWICE, task")
A("                     completed; PR#30: task COMPLETED while step 1 is `running`.")
A("    probe_g01_g03.py G01 a3r3: task failed, step outcome `skipped`, events `task.outcome` +")
A("                     `task.failed`; a6r3: task failed; PR#30: task COMPLETED.")
A("                     G03 a3r3: step outcome `failed`, episode `failed` (achievement")
A("                     `not_achieved`), no guidance, no permission belief; a6r3: episode `denied`,")
A("                     `denied: [0]`; PR#30: episode `failed` but a permission belief is derived.")
A("    probe_c03.py     a6r3 / a3r3 / a10 with `required=False`: goal completed, steps")
A("                     [succeeded, skipped], episode completed, no positive knowledge about the")
A("                     optional resource; PR#30: no optionality field, goal blocked, episode failed.")
A("    probe_c06_success.py  HTTP 200 + `http_status_ok`: PR#30 and a3r3 complete; a6r3, a10 and main")
A("                     fail verification (step error \"verification failed\").")
A("    probe_c07_unknown.py  unknown policy: a3r3 records `verification.unverifiable` with outcome")
A("                     `unverifiable` and achievement `unverified`; a6r3 and PR#30 record")
A("                     `verification.failed`.")
A("")
A("=" * 100)
A("FAILURE REASONS (first assertion message of each failing test)")
A("=" * 100)
for n, sha, ref in trees:
    r = res[n]
    A(f"{n} ({sha}) - {ref}")
    for t, (et, msg) in sorted(r["fails"].items()):
        A(f"    {t:<66}{msg}")
    A("")
A("=" * 100)
A("OTHER FAILING FUNCTIONS OF THE ROUND 2 MODULES (not registered gates)")
A("=" * 100)
for n, sha, ref in trees:
    r = res[n]
    A(f"{n:<8}{sha}: " + (", ".join(x.replace("test_", "") for x in r["other"]) or "(none)"))
A("")
A("=" * 100)
A("APPENDIX - `pytest -ra` SHORT SUMMARY OF EVERY RUN (verbatim, long lines truncated)")
A("=" * 100)
for n, sha, ref in trees:
    txt = (tmp/f"allgates-{n}.txt").read_text()
    i = txt.find("=========================== short test summary info")
    A(""); A("#" * 100); A(f"# {n}  {sha}  {ref}"); A("#" * 100)
    body = txt[i:].rstrip() if i >= 0 else txt[-3000:]
    for ln in body.splitlines():
        A(ln[:257] + "..." if len(ln) > 260 else ln)
(ev/"round3-gate-matrix.txt").write_text("\n".join(L) + "\n")
print("wrote", (ev/"round3-gate-matrix.txt").stat().st_size)
L2 = ["ARION ROUND 3 - ROUND 2 GATE MATRIX ON EVERY ACTIVE HEAD", "=" * 78,
      "Date (UTC): 2026-12-04   Author: Agent 1",
      "Identical to the Round 2 table in round3-gate-matrix.txt (same runs).", "",
      f"    {'tree':<8}{'sha':<9}" + "".join(f"{c:<12}" for c in r2cols) + "other"]
for n, sha, ref in trees:
    r = res[n]
    L2.append(f"    {n:<8}{sha:<9}" + "".join(f"{cell(c not in r['r2']):<12}" for c in r2cols) + str(len(r["other"])))
(ev/"round3-round2-gate-matrix.txt").write_text("\n".join(L2) + "\n")
json.dump({"gate_map": r2map, "results": res}, open(ev/"round3-round2-gate-matrix.json","w"), indent=1)
print("wrote round2 matrix; harness errors:", sum(len(res[n]["harness"]) for n,_,_ in trees))

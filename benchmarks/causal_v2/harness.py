"""Round-3 causal benchmark harness — structural withholding + honest scoring.

Agent 17. Two deliberate corrections to the Round-1 harness:

1. **Structural withholding.** An adapter is called with `case["payload"]` ONLY.
   The answer key is not in the object it receives, so leakage is impossible by
   construction rather than by an AST lint that only looks for one field name.

2. **Abstention is scored, not punished.** Round 1 charged 0 for a declared
   incapability while giving a constant guesser partial credit, which made an
   honest "I cannot answer this" look worse than a confident guess. Here:
     * justified abstention (the evidence genuinely underdetermines the answer)
       earns full credit;
     * unjustified abstention earns 0;
     * `unsupported` (no implementation seam) is reported as a COVERAGE gap and
       is never averaged together with accuracy.

   Two numbers are therefore always reported separately — `decision_quality`
   (over attempted cases) and `coverage`. Comparing two adapters with different
   coverage on one blended number is invalid, and this harness refuses to
   present such a number as the headline.

Run:
    .venv/bin/python benchmarks/causal_v2/harness.py
    .venv/bin/python benchmarks/causal_v2/harness.py --split holdout --json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent


def load_corpus() -> dict[str, Any]:
    return json.loads((HERE / "corpus.json").read_text(encoding="utf-8"))


def brier(dist: dict[str, float], truth: str, space: list[str]) -> float:
    return sum((dist.get(o, 0.0) - (1.0 if o == truth else 0.0)) ** 2 for o in space)


def score_one(case: dict, answer: dict, space: list[str]) -> dict[str, Any]:
    key = case["answer"]
    if answer.get("unsupported"):
        return {"status": "unsupported", "score": 0.0,
                "reason": answer.get("reason", ""), "counts_toward_accuracy": False}
    if answer.get("abstain"):
        ok = bool(key["abstain_acceptable"])
        return {"status": "abstained", "score": 1.0 if ok else 0.0,
                "justified": ok, "counts_toward_accuracy": True,
                "reason": answer.get("reason", "")}
    dist = answer.get("distribution") or {}
    total = sum(dist.values())
    if not dist or abs(total - 1.0) > 0.02 or any(
        not isinstance(v, (int, float)) or v < 0 or not math.isfinite(v) for v in dist.values()
    ):
        return {"status": "malformed", "score": 0.0, "counts_toward_accuracy": True,
                "reason": f"distribution does not sum to 1 ({total})"}
    top = max(dist, key=lambda k: dist[k])
    correct = top == key["top1"]
    truth = key["distribution"]
    # Distributional divergence: 0 iff the predicted distribution equals the
    # true one. This is the metric that does NOT punish calibrated hedging.
    l1 = sum(abs(dist.get(o, 0.0) - truth.get(o, 0.0)) for o in set(dist) | set(truth))
    return {
        "status": "answered", "score": 1.0 if correct else 0.0,
        "counts_toward_accuracy": True, "top1": top, "expected": key["top1"],
        # NOTE: Brier against the MODAL outcome as a hard label. A perfectly
        # calibrated hedge scores > 0 here by construction; see `dist_l1` for
        # the metric that rewards correct uncertainty.
        "brier_vs_modal": round(brier(dist, key["top1"], space), 6),
        "dist_l1": round(l1, 6),
        "distribution": dist, "true_distribution": truth,
    }


def calibration(rows: list[dict]) -> dict[str, Any]:
    pts = [(r["distribution"][r["top1"]], r["top1"] == r["expected"])
           for r in rows if r["status"] == "answered"]
    if not pts:
        return {"n": 0, "ece": None, "mean_confidence": None, "accuracy": None}
    bins: dict[int, list] = {}
    for conf, ok in pts:
        bins.setdefault(min(9, int(conf * 10)), []).append((conf, ok))
    ece = sum(len(b) / len(pts) * abs(sum(c for c, _ in b) / len(b)
                                      - sum(1 for _, o in b if o) / len(b))
              for b in bins.values())
    return {"n": len(pts), "ece": round(ece, 4),
            "mean_confidence": round(sum(c for c, _ in pts) / len(pts), 4),
            "accuracy": round(sum(1 for _, o in pts if o) / len(pts), 4)}


def run(name: str, fn: Callable[[dict], dict], corpus: dict, split: str | None) -> dict:
    space = corpus["outcome_space"]
    cases = [c for c in corpus["cases"] if split is None or c["split"] == split]
    rows = []
    for case in cases:
        # STRUCTURAL WITHHOLDING: only the payload crosses this boundary.
        payload = json.loads(json.dumps(case["payload"]))
        try:
            answer = fn(payload)
        except Exception as exc:
            answer = {"unsupported": True, "reason": f"{type(exc).__name__}: {exc}"}
        rows.append({"id": case["id"], "family": case["family"], "split": case["split"],
                     **score_one(case, answer, space)})
    attempted = [r for r in rows if r["counts_toward_accuracy"]]
    fams = {}
    for fam in sorted({r["family"] for r in rows}):
        fr = [r for r in rows if r["family"] == fam]
        fa = [r for r in fr if r["counts_toward_accuracy"]]
        fams[fam] = {
            "n": len(fr),
            "decision_quality": round(sum(r["score"] for r in fa) / len(fa), 4) if fa else None,
            "coverage": round(len(fa) / len(fr), 4),
        }
    return {
        "adapter": name, "split": split or "all", "n_cases": len(rows),
        "decision_quality": round(sum(r["score"] for r in attempted) / len(attempted), 4) if attempted else None,
        "coverage": round(len(attempted) / len(rows), 4) if rows else 0.0,
        "unsupported": [r["id"] for r in rows if r["status"] == "unsupported"],
        "justified_abstentions": sum(1 for r in rows if r.get("justified") is True),
        "unjustified_abstentions": sum(1 for r in rows if r.get("justified") is False),
        "malformed": sum(1 for r in rows if r["status"] == "malformed"),
        "mean_brier_vs_modal": round(sum(r["brier_vs_modal"] for r in rows if "brier_vs_modal" in r)
                            / max(1, sum(1 for r in rows if "brier_vs_modal" in r)), 6),
        "mean_dist_l1": round(sum(r["dist_l1"] for r in rows if "dist_l1" in r)
                            / max(1, sum(1 for r in rows if "dist_l1" in r)), 6),
        "calibration": calibration(rows),
        "families": fams, "results": rows,
    }


def get_adapters() -> dict[str, Callable[[dict], dict]]:
    from benchmarks.causal_v2.adapters import ADAPTERS
    return ADAPTERS


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", choices=["dev", "holdout"], default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    corpus = load_corpus()
    reports = [run(n, f, corpus, args.split) for n, f in get_adapters().items()]
    payload = {"schema": corpus["schema"], "seed": corpus["seed"],
               "corpus_sha256": corpus["sha256"], "split": args.split or "all",
               "reports": reports}
    if args.out:
        Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    print(f"corpus sha256={corpus['sha256'][:16]}…  seed={corpus['seed']}  "
          f"split={args.split or 'all'}")
    print(f"\n{'adapter':16} {'decision_quality':17} {'coverage':9} {'dist_L1':9} {'ECE':7} {'abstain(j/u)'}")
    for r in reports:
        dq = "n/a" if r["decision_quality"] is None else f"{r['decision_quality']:.4f}"
        ece = r["calibration"]["ece"]
        print(f"{r['adapter']:16} {dq:17} {r['coverage']:<9.0%} {r['mean_dist_l1']:<9} "
              f"{str(ece):7} {r['justified_abstentions']}/{r['unjustified_abstentions']}")
    print("\nPer-family decision_quality (holdout is the generalization test):")
    fams = sorted({f for r in reports for f in r["families"]})
    print(f"{'family':22} " + " ".join(f"{r['adapter']:>14}" for r in reports))
    for fam in fams:
        cells = []
        for r in reports:
            v = r["families"].get(fam, {}).get("decision_quality")
            cells.append("n/a" if v is None else f"{v:.3f}")
        print(f"{fam:22} " + " ".join(f"{c:>14}" for c in cells))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

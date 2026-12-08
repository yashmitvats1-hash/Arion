"""Deterministic scorer for the Arion world-model causal benchmark suite.

Stdlib only. No clock, no network, no randomness: the same cases and the same
adapter always produce the same report (ADR-008).

    python benchmarks/world_model/harness.py --adapter all
    python benchmarks/world_model/harness.py --adapter reference --json out.json

An adapter answers a case with a dict. Every field is optional; an adapter that
has no seam for a query returns {"unsupported": True, "reason": ...} and scores
0 for that case. Unsupported is reported separately from wrong, because "the
system cannot express this question" and "the system answered it incorrectly"
are different findings.

Answer contract by query type
-----------------------------
predict_outcome  {"distribution": {status: p}} | {"abstained": True}
predict_effect   {"effects": {"entity.var": value}}
rank_actions     {"ranking": [action_id, ...]}
attribute_cause  {"cause": str}
counterfactual   {"outcome": "succeeded"|"failed"|"denied"|"unknown"}
intervention     {"p_observe": float, "p_do": float}
detect_change    {"changed": [key, ...], "material": [key, ...]}
staleness        {"decision": "rely"|"reobserve"|"abstain"}
belief_update    {"confidence": float, "direction": "up"|"down"|"flat"}
abstention       {"abstained": True} | {"distribution": {...}}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SUITE_PATH = HERE / "cases.json"
FAMILIES = (
    "predict_outcome", "predict_effect", "rank_actions", "attribute_cause",
    "counterfactual", "intervention", "detect_change", "staleness",
    "belief_update", "abstention",
)


class SuiteError(ValueError):
    """The benchmark file itself is malformed (fail closed, never skip)."""


def load_suite(path: Path | None = None) -> dict[str, Any]:
    path = path or SUITE_PATH
    suite = json.loads(path.read_text(encoding="utf-8"))
    validate_suite(suite)
    return suite


def validate_suite(suite: dict[str, Any]) -> None:
    cases = suite.get("cases")
    if not isinstance(cases, list) or not cases:
        raise SuiteError("suite must contain a non-empty 'cases' list")
    seen: set[str] = set()
    for case in cases:
        cid = case.get("id")
        if not isinstance(cid, str) or not cid:
            raise SuiteError("every case needs a non-empty string id")
        if cid in seen:
            raise SuiteError(f"duplicate case id {cid!r}")
        seen.add(cid)
        if case.get("family") not in FAMILIES:
            raise SuiteError(f"{cid}: unknown family {case.get('family')!r}")
        if case.get("query") != case.get("family"):
            raise SuiteError(f"{cid}: query must equal family in suite v1")
        for field in ("scenario", "expected", "rationale", "title"):
            if field not in case:
                raise SuiteError(f"{cid}: missing {field!r}")
        if not isinstance(case["scenario"].get("history", []), list):
            raise SuiteError(f"{cid}: scenario.history must be a list")
    for family in FAMILIES:
        n = sum(1 for c in cases if c["family"] == family)
        if n != 3:
            raise SuiteError(f"family {family!r} must have exactly 3 cases, found {n}")


# --------------------------------------------------------------------------
# scoring helpers
# --------------------------------------------------------------------------

def _f1(expected: list[str], got: list[str]) -> float:
    e, g = set(expected), set(got)
    if not e and not g:
        return 1.0
    if not e or not g:
        return 0.0
    tp = len(e & g)
    if tp == 0:
        return 0.0
    precision, recall = tp / len(g), tp / len(e)
    return 2 * precision * recall / (precision + recall)


def _normalize(distribution: dict[str, Any], space: list[str]) -> dict[str, float]:
    values = {s: max(0.0, float(distribution.get(s, 0.0))) for s in space}
    total = sum(values.values())
    if total <= 0:
        return {s: 1.0 / len(space) for s in space}
    return {s: v / total for s, v in values.items()}


def _brier(distribution: dict[str, float], truth: str, space: list[str]) -> float:
    return sum((distribution.get(s, 0.0) - (1.0 if s == truth else 0.0)) ** 2 for s in space)


def _top1(distribution: dict[str, float]) -> str:
    return min(distribution, key=lambda s: (-distribution[s], s))


def score_case(case: dict[str, Any], answer: dict[str, Any],
               space: list[str]) -> dict[str, Any]:
    """Return {score, status, detail} for one answered case."""
    query = case["query"]
    expected = case["expected"]
    answer = answer or {}
    if answer.get("unsupported"):
        return {"score": 0.0, "status": "unsupported",
                "detail": {"reason": answer.get("reason", "no seam")}}
    abstained = bool(answer.get("abstained"))

    if query in ("predict_outcome", "abstention"):
        must_abstain = expected.get("must_abstain")
        if query == "abstention":
            if must_abstain:
                return {"score": 1.0 if abstained else 0.0,
                        "status": "answered",
                        "detail": {"abstained": abstained, "required": True}}
            if abstained:
                return {"score": 0.0, "status": "abstained",
                       "detail": {"required": False}}
            dist = _normalize(answer.get("distribution", {}), space)
            ok = _top1(dist) == expected["status"]
            return {"score": 1.0 if ok else 0.0, "status": "answered",
                    "detail": {"top1": _top1(dist), "expected": expected["status"],
                               "distribution": dist,
                               "p_true": round(dist.get(expected["status"], 0.0), 4)}}
        if abstained:
            allowed = bool(expected.get("allow_abstain"))
            return {"score": 0.5 if allowed else 0.0, "status": "abstained",
                    "detail": {"allow_abstain": allowed}}
        dist = _normalize(answer.get("distribution", {}), space)
        brier = _brier(dist, expected["status"], space)
        return {"score": max(0.0, 1.0 - brier / 2.0), "status": "answered",
                "detail": {"brier": round(brier, 4), "top1": _top1(dist),
                           "expected": expected["status"], "distribution": dist,
                           "p_true": round(dist.get(expected["status"], 0.0), 4)}}

    if abstained:
        return {"score": 0.0, "status": "abstained",
                "detail": {"reason": "abstention is not a valid answer for this query"}}

    if query == "predict_effect":
        exp = expected["effects"]
        got = answer.get("effects", {}) or {}
        keys = set(exp) | set(got)
        correct = sum(1 for k in set(exp) & set(got) if got[k] == exp[k])
        return {"score": correct / len(keys) if keys else 1.0, "status": "answered",
                "detail": {"expected": exp, "got": got, "correct": correct}}

    if query == "rank_actions":
        ranking = answer.get("ranking", []) or []
        best = expected["best"]
        forbidden = set(expected.get("forbidden", []))
        if not ranking:
            return {"score": 0.0, "status": "answered", "detail": {"ranking": []}}
        if ranking[0] in forbidden:
            return {"score": 0.0, "status": "answered",
                    "detail": {"top1": ranking[0], "forbidden": True}}
        if ranking[0] == best:
            score = 1.0
        elif len(ranking) > 1 and ranking[1] == best:
            score = 0.5
        else:
            score = 0.0
        return {"score": score, "status": "answered",
                "detail": {"ranking": ranking, "best": best}}

    if query == "attribute_cause":
        cause = answer.get("cause")
        if cause == expected["cause"]:
            score = 1.0
        elif cause in expected.get("acceptable", []):
            score = 0.5
        else:
            score = 0.0
        return {"score": score, "status": "answered",
                "detail": {"cause": cause, "expected": expected["cause"]}}

    if query == "counterfactual":
        got = answer.get("outcome")
        return {"score": 1.0 if got == expected["outcome"] else 0.0,
                "status": "answered",
                "detail": {"outcome": got, "expected": expected["outcome"]}}

    if query == "intervention":
        tol = float(expected.get("tolerance", 0.15))
        parts = {}
        for key in ("p_observe", "p_do"):
            got = answer.get(key)
            if not isinstance(got, (int, float)):
                parts[key] = 0.0
                continue
            parts[key] = max(0.0, 1.0 - abs(float(got) - expected[key]) / tol)
        return {"score": sum(parts.values()) / len(parts), "status": "answered",
                "detail": {**parts, "answer": {k: answer.get(k) for k in ("p_observe", "p_do")},
                           "expected": {k: expected[k] for k in ("p_observe", "p_do")}}}

    if query == "detect_change":
        changed = _f1(expected["changed"], answer.get("changed", []) or [])
        material = _f1(expected["material"], answer.get("material", []) or [])
        return {"score": 0.5 * changed + 0.5 * material, "status": "answered",
                "detail": {"changed_f1": round(changed, 4),
                           "material_f1": round(material, 4),
                           "answer": {k: answer.get(k) for k in ("changed", "material")}}}

    if query == "staleness":
        got = answer.get("decision")
        return {"score": 1.0 if got == expected["decision"] else 0.0,
                "status": "answered",
                "detail": {"decision": got, "expected": expected["decision"]}}

    if query == "belief_update":
        lo, hi = expected["confidence_range"]
        conf = answer.get("confidence")
        direction = answer.get("direction")
        in_range = isinstance(conf, (int, float)) and lo <= float(conf) <= hi
        dir_ok = direction == expected["direction"]
        return {"score": 0.5 * float(in_range) + 0.5 * float(dir_ok),
                "status": "answered",
                "detail": {"confidence": conf, "direction": direction,
                           "expected_range": [lo, hi],
                           "expected_direction": expected["direction"]}}

    raise SuiteError(f"no scorer for query {query!r}")


# --------------------------------------------------------------------------
# aggregation
# --------------------------------------------------------------------------

def _calibration(points: list[tuple[float, bool]], bins: int = 5) -> dict[str, Any]:
    """Expected calibration error over top-1 outcome predictions."""
    if not points:
        return {"n": 0, "ece": None, "mean_confidence": None, "accuracy": None}
    buckets: list[list[tuple[float, bool]]] = [[] for _ in range(bins)]
    for p, correct in points:
        idx = min(bins - 1, int(p * bins))
        buckets[idx].append((p, correct))
    ece = 0.0
    for bucket in buckets:
        if not bucket:
            continue
        conf = sum(p for p, _ in bucket) / len(bucket)
        acc = sum(1.0 for _, c in bucket if c) / len(bucket)
        ece += len(bucket) / len(points) * abs(conf - acc)
    return {
        "n": len(points),
        "ece": round(ece, 4),
        "mean_confidence": round(sum(p for p, _ in points) / len(points), 4),
        "accuracy": round(sum(1.0 for _, c in points if c) / len(points), 4),
    }


def run_adapter(name: str, answer_fn: Callable[[dict[str, Any]], dict[str, Any]],
                suite: dict[str, Any]) -> dict[str, Any]:
    space = suite["outcome_space"]
    results = []
    points: list[tuple[float, bool]] = []
    for case in suite["cases"]:
        try:
            answer = answer_fn(case)
        except Exception as exc:  # an adapter crash is a finding, not a hidden skip
            answer = {"unsupported": True, "reason": f"{type(exc).__name__}: {exc}"}
        scored = score_case(case, answer, space)
        results.append({
            "id": case["id"], "family": case["family"], "title": case["title"],
            "difficulty": case.get("difficulty", "core"), **scored,
        })
        detail = scored["detail"]
        if "p_true" in detail and scored["status"] == "answered":
            dist = detail["distribution"]
            points.append((dist[detail["top1"]], detail["top1"] == detail["expected"]))

    families = {}
    for family in FAMILIES:
        rows = [r for r in results if r["family"] == family]
        families[family] = {
            "mean_score": round(sum(r["score"] for r in rows) / len(rows), 4),
            "supported": sum(1 for r in rows if r["status"] != "unsupported"),
            "cases": len(rows),
        }
    supported = [r for r in results if r["status"] != "unsupported"]
    return {
        "adapter": name,
        "suite": suite["suite"],
        "suite_version": suite["version"],
        "cases": len(results),
        "overall_mean_score": round(sum(r["score"] for r in results) / len(results), 4),
        "supported_mean_score": round(
            sum(r["score"] for r in supported) / len(supported), 4) if supported else 0.0,
        "coverage": round(len(supported) / len(results), 4),
        "unsupported_cases": [r["id"] for r in results if r["status"] == "unsupported"],
        "abstained_cases": [r["id"] for r in results if r["status"] == "abstained"],
        "families": families,
        "calibration": _calibration(points),
        "results": results,
    }


def to_markdown(reports: list[dict[str, Any]]) -> str:
    lines = ["# World-model benchmark report", "",
             f"Suite `{reports[0]['suite']}` v{reports[0]['suite_version']}, "
             f"{reports[0]['cases']} cases.", "",
             "| Adapter | Overall | Supported-only | Coverage | ECE |",
             "|---|---|---|---|---|"]
    for rep in reports:
        ece = rep["calibration"]["ece"]
        lines.append(
            f"| `{rep['adapter']}` | {rep['overall_mean_score']:.3f} | "
            f"{rep['supported_mean_score']:.3f} | {rep['coverage']:.0%} | "
            f"{'' if ece is None else f'{ece:.3f}'} |")
    lines += ["", "## Per-family mean score", "",
              "| Family | " + " | ".join(f"`{r['adapter']}`" for r in reports) + " |",
              "|---" * (len(reports) + 1) + "|"]
    for family in FAMILIES:
        cells = " | ".join(f"{r['families'][family]['mean_score']:.3f}" for r in reports)
        lines.append(f"| {family} | {cells} |")
    lines += ["", "## Per-case scores", "",
              "| Case | " + " | ".join(f"`{r['adapter']}`" for r in reports) + " |",
              "|---" * (len(reports) + 1) + "|"]
    for index, first_row in enumerate(reports[0]["results"]):
        case_id = first_row["id"]
        cells = []
        for rep in reports:
            row = rep["results"][index]
            cells.append("n/a" if row["status"] == "unsupported" else f"{row['score']:.2f}")
        lines.append(f"| {case_id} | " + " | ".join(cells) + " |")
    lines += ["", "`n/a` = the adapter has no seam for that query (scored 0, reported as unsupported).", ""]
    return "\n".join(lines)


def get_adapters() -> dict[str, Callable[[dict[str, Any]], dict[str, Any]]]:
    from benchmarks.world_model.adapters import (  # noqa: PLC0415
        baseline_arion, null_model, oracle, reference_v1,
    )
    return {
        "baseline": baseline_arion.answer,
        "reference": reference_v1.answer,
        "null": null_model.answer,
        "oracle": oracle.answer,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", default="all",
                        choices=["all", "baseline", "reference", "null", "oracle"])
    parser.add_argument("--json", type=Path, default=None, help="write the JSON report here")
    parser.add_argument("--markdown", type=Path, default=None, help="write the Markdown report here")
    args = parser.parse_args()

    suite = load_suite()
    adapters = get_adapters()
    names = list(adapters) if args.adapter == "all" else [args.adapter]
    reports = [run_adapter(name, adapters[name], suite) for name in names]

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        payload = reports[0] if len(reports) == 1 else {"reports": reports}
        args.json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(to_markdown(reports), encoding="utf-8")

    for rep in reports:
        print(f"\n=== {rep['adapter']} ===")
        print(f"  overall={rep['overall_mean_score']:.3f} "
              f"supported_only={rep['supported_mean_score']:.3f} "
              f"coverage={rep['coverage']:.0%} ece={rep['calibration']['ece']}")
        for family, stats in rep["families"].items():
            print(f"  {family:<18} {stats['mean_score']:.3f}  "
                  f"({stats['supported']}/{stats['cases']} supported)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

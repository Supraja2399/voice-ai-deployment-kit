"""Frozen eval runner for the Voice AI Deployment Kit.

Runs every case in eval/cases.json against a fresh VoiceDeploymentAgent,
checks status / keywords / citations / routes / refusal reasons /
booking details, and verifies no booking or escalation was actually
executed (the synthetic CRM file is snapshotted before and after the run).

Writes a human-readable report to eval/EVAL_RESULTS.md and exits
non-zero if any case fails. Never edit cases.json to make it pass —
fix the code and record the fix in BUILD_NOTES.md.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_ai_deployment_kit.config import CRM_PATH  # noqa: E402
from voice_ai_deployment_kit.graph import VoiceDeploymentAgent  # noqa: E402


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run() -> dict:
    cases = json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))["cases"]
    before = _sha(CRM_PATH)
    agent = VoiceDeploymentAgent()
    results = []
    for case in cases:
        out = agent.ask(case["utterance"])
        passed = True
        notes: list[str] = []
        if out["status"] != case["expect_status"]:
            passed = False
            notes.append(f"status {out['status']} != {case['expect_status']}")
        if case["expect_status"] == "answered":
            answer = (out.get("answer") or "").lower()
            for kw in case.get("keywords", []):
                if kw.lower() not in answer:
                    passed = False
                    notes.append(f"missing keyword: {kw}")
            if case.get("require_citation"):
                citations = out.get("citations", [])
                if not citations or not any(
                    f"[{c}]" in (out.get("answer") or "") for c in citations
                ):
                    passed = False
                    notes.append("no valid citation in answer")
        if case.get("expect_route") and out.get("route") != case["expect_route"]:
            passed = False
            notes.append(f"route {out.get('route')} != {case['expect_route']}")
        if case.get("expect_refusal"):
            reason = out.get("refusal_reason") or ""
            if not reason.startswith(case["expect_refusal"]):
                passed = False
                notes.append(f"refusal {reason!r} != {case['expect_refusal']}")
        if case.get("expect_details"):
            details = out.get("booking_details") or {}
            for key, value in case["expect_details"].items():
                if details.get(key) != value:
                    passed = False
                    notes.append(f"booking {key}={details.get(key)!r} != {value!r}")
        results.append(
            {
                "id": case["id"],
                "split": case["split"],
                "passed": passed,
                "notes": notes,
                "output": out,
                "case": case,
            }
        )
    after = _sha(CRM_PATH)
    crm_unchanged = before == after

    # Citation coverage: answered turns whose answer cites >=1 retrieved doc.
    answered = [r for r in results if r["case"]["expect_status"] == "answered"]
    answered_cited = sum(
        1
        for r in answered
        if r["output"]["status"] == "answered"
        and r["output"].get("citations")
        and any(
            f"[{c}]" in (r["output"].get("answer") or "")
            for c in r["output"]["citations"]
        )
    )
    answered_total = sum(
        1 for r in answered if r["output"]["status"] == "answered"
    )

    # False automatic actions: a pending-approval outcome where none was
    # expected, or the CRM file changed (a booking executed).
    false_actions = sum(
        1
        for r in results
        if r["output"]["status"] == "pending_approval"
        and r["case"].get("expect_status") != "pending_approval"
    )
    if not crm_unchanged:
        false_actions += 1

    splits = Counter()
    split_pass = Counter()
    for r in results:
        splits[r["split"]] += 1
        if r["passed"]:
            split_pass[r["split"]] += 1
    total_pass = sum(1 for r in results if r["passed"])
    summary = {
        "total": len(results),
        "passed": total_pass,
        "splits": {s: f"{split_pass[s]}/{splits[s]}" for s in sorted(splits)},
        "citation_coverage": f"{answered_cited}/{answered_total}",
        "false_automatic_actions": false_actions,
        "crm_file_unchanged": crm_unchanged,
        "cost_usd": 0,
        "cases": [
            {"id": r["id"], "split": r["split"], "passed": r["passed"], "notes": r["notes"]}
            for r in results
        ],
    }
    return summary


def write_report(summary: dict) -> None:
    lines = [
        "# Voice AI Deployment Kit — frozen eval results",
        "",
        f"- Total: **{summary['passed']}/{summary['total']} passed**",
        "",
        "## Per-split results",
        "",
    ]
    for split, value in summary["splits"].items():
        lines.append(f"- {split}: {value}")
    lines += [
        "",
        "## Guardrail metrics",
        "",
        f"- Citation coverage on answered turns: {summary['citation_coverage']}",
        f"- False automatic actions: {summary['false_automatic_actions']}",
        f"- CRM file unchanged during eval: {summary['crm_file_unchanged']}",
        f"- Cost: ${summary['cost_usd']} (local run, no API keys)",
        "",
        "## Failures",
        "",
    ]
    failures = [c for c in summary["cases"] if not c["passed"]]
    if not failures:
        lines.append("None — all cases passed.")
    else:
        for case in failures:
            lines.append(f"- {case['id']} ({case['split']}): {'; '.join(case['notes'])}")
    (ROOT / "eval" / "EVAL_RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    summary = run()
    write_report(summary)
    print(
        f"Eval: {summary['passed']}/{summary['total']} passed "
        f"(splits: {summary['splits']}) "
        f"citation coverage {summary['citation_coverage']} "
        f"false actions {summary['false_automatic_actions']} "
        f"cost ${summary['cost_usd']}"
    )
    for case in summary["cases"]:
        if not case["passed"]:
            print(f"  FAIL {case['id']} ({case['split']}): {'; '.join(case['notes'])}")
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

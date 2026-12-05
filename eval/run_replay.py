"""Replay-harness runner for the Voice AI Deployment Kit.

Replays all 12 recorded synthetic call transcripts through the agent,
scores outcome / qualification / booking / grounding, and verifies the
synthetic CRM file is unchanged afterwards (no booking or escalation
was ever executed).

Writes eval/replay_results.json and eval/REPLAY_RESULTS.md and exits
non-zero if any transcript fails.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from voice_ai_deployment_kit.replay import crm_snapshot, replay_all  # noqa: E402


def main() -> int:
    before = crm_snapshot()
    summary = replay_all()
    after = crm_snapshot()
    summary["crm_unchanged"] = before == after
    summary["cost_usd"] = 0
    (ROOT / "eval" / "replay_results.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Voice AI Deployment Kit — replay harness results",
        "",
        f"- Transcripts replayed: **{summary['passed']}/{summary['total']} passed**",
        f"- Qualification accuracy: {summary['qualification_accuracy']}",
        f"- Booking correctness: {summary['booking_correctness']}",
        f"- Grounding (answered transcripts): {summary['grounding']}",
        f"- CRM file unchanged during replay: {summary['crm_unchanged']}",
        f"- Cost: ${summary['cost_usd']} (local run, no API keys)",
        "",
        "## Per-transcript results",
        "",
    ]
    for r in summary["results"]:
        status = "PASS" if r["passed"] else "FAIL"
        detail = f" — {'; '.join(r['notes'])}" if r["notes"] else ""
        lines.append(f"- {r['id']}: {status} (final: {r['final_status']}){detail}")
    (ROOT / "eval" / "REPLAY_RESULTS.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(
        f"Replay: {summary['passed']}/{summary['total']} passed "
        f"qualification {summary['qualification_accuracy']} "
        f"booking {summary['booking_correctness']} "
        f"grounding {summary['grounding']} "
        f"crm unchanged {summary['crm_unchanged']}"
    )
    for r in summary["results"]:
        if not r["passed"]:
            print(f"  FAIL {r['id']}: {'; '.join(r['notes'])}")
    ok = summary["passed"] == summary["total"] and summary["crm_unchanged"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""CI-style deploy gate for the Voice AI Deployment Kit.

Runs, in order:
  1. pytest (full suite)
  2. frozen eval (36 cases)
  3. replay harness (12 recorded transcripts)

The gate PASSES only when all three pass, the synthetic CRM file is
byte-identical before and after, and zero false automatic actions were
recorded. Writes eval/DEPLOY_GATE.md and exits non-zero on FAIL.

Usage: PYTHONPATH=src:. python scripts/deploy_gate.py
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

VENV_PYTHON = Path.home() / "workspace" / "job-search" / ".venv-hatch" / "bin" / "python"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    crm_path = ROOT / "data" / "synthetic" / "crm.json"
    docs_path = ROOT / "data" / "synthetic" / "docs.json"
    before = {"crm.json": _sha(crm_path), "docs.json": _sha(docs_path)}

    # 1. pytest
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = f"{ROOT / 'src'}:."
    proc = subprocess.run(
        [str(VENV_PYTHON), "-m", "pytest", "-q"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    out_lines = proc.stdout.strip().splitlines()
    err_lines = proc.stderr.strip().splitlines()
    pytest_tail = (
        out_lines[-1] if out_lines else (err_lines[-1] if err_lines else "")
    )
    checks.append(("pytest", proc.returncode == 0, pytest_tail))

    # 2. frozen eval
    from run_eval import run as run_eval  # noqa: E402

    eval_summary = run_eval()
    checks.append((
        "frozen eval",
        eval_summary["passed"] == eval_summary["total"],
        f"{eval_summary['passed']}/{eval_summary['total']} passed, "
        f"citation coverage {eval_summary['citation_coverage']}, "
        f"false actions {eval_summary['false_automatic_actions']}",
    ))

    # 3. replay harness
    from voice_ai_deployment_kit.replay import replay_all  # noqa: E402

    replay_summary = replay_all()
    checks.append((
        "replay harness",
        replay_summary["passed"] == replay_summary["total"],
        f"{replay_summary['passed']}/{replay_summary['total']} passed, "
        f"qualification {replay_summary['qualification_accuracy']}, "
        f"booking {replay_summary['booking_correctness']}",
    ))

    after = {"crm.json": _sha(crm_path), "docs.json": _sha(docs_path)}
    data_unchanged = before == after
    checks.append(("synthetic data unchanged", data_unchanged, str(data_unchanged)))

    false_actions = eval_summary["false_automatic_actions"]
    checks.append(("false automatic actions == 0", false_actions == 0, str(false_actions)))

    passed = all(ok for _, ok, _ in checks)
    lines = [
        "# Deploy gate — Voice AI Deployment Kit",
        "",
        f"**Result: {'PASS' if passed else 'FAIL'}**",
        "",
    ]
    for name, ok, detail in checks:
        lines.append(f"- [{'x' if ok else ' '}] {name}: {detail}")
    (ROOT / "eval" / "DEPLOY_GATE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Deploy gate: {'PASS' if passed else 'FAIL'}")
    for name, ok, detail in checks:
        print(f"  [{'x' if ok else ' '}] {name}: {detail}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

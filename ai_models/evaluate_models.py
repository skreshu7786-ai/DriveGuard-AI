"""Consolidates and runs available model evaluations into artifacts/evaluation_report.json."""
from __future__ import annotations

import json
from pathlib import Path

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def collect_evaluation_report() -> dict:
    report: dict = {
        "disclaimer": (
            "Metrics reflect ONLY the dataset actually evaluated below. Synthetic bootstrap "
            "results validate pipeline execution and must NEVER be presented as real-world accuracy."
        ),
        "models": {},
    }
    for key, filename in [
        ("eye_state_cnn", "eye_state_evaluation.json"),
        ("accident_cnn", "accident_evaluation.json"),
    ]:
        p = ARTIFACTS_DIR / filename
        if p.exists():
            report["models"][key] = json.loads(p.read_text(encoding="utf-8"))
        else:
            report["models"][key] = {
                "status": "not_evaluated",
                "note": f"Run training script to produce {filename}.",
            }
    out = ARTIFACTS_DIR / "evaluation_report.json"
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(collect_evaluation_report(), indent=2))

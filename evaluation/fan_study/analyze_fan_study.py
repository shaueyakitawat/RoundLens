"""Analysis script for Phase 8B fan study responses (refuses fabricated/empty runs)."""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any


def analyze_responses(responses_path: Path) -> dict[str, Any]:
    data = json.loads(responses_path.read_text())
    participants = data.get("participants", [])
    if not participants:
        return {
            "study_status": "NOT_YET_EVALUATED",
            "participant_count": 0,
            "response_count": 0,
            "message": "No human participant responses recorded yet.",
        }

    pre_scores: list[float] = []
    post_scores: list[float] = []
    usefulness: list[int] = []
    readability: list[int] = []
    novelty_counts = {"Yes": 0, "Somewhat": 0, "No": 0}

    for p in participants:
        for item in p.get("responses", []):
            if "pre_score" in item:
                pre_scores.append(float(item["pre_score"]))
            if "post_score" in item:
                post_scores.append(float(item["post_score"]))
            if "usefulness" in item:
                usefulness.append(int(item["usefulness"]))
            if "readability" in item:
                readability.append(int(item["readability"]))
            nov = item.get("novelty")
            if nov in novelty_counts:
                novelty_counts[nov] += 1

    return {
        "study_status": "EVALUATED",
        "participant_count": len(participants),
        "response_count": len(usefulness),
        "pre_comprehension_mean": round(statistics.mean(pre_scores), 4) if pre_scores else None,
        "post_comprehension_mean": round(statistics.mean(post_scores), 4) if post_scores else None,
        "usefulness_mean": round(statistics.mean(usefulness), 4) if usefulness else None,
        "usefulness_median": statistics.median(usefulness) if usefulness else None,
        "readability_mean": round(statistics.mean(readability), 4) if readability else None,
        "readability_median": statistics.median(readability) if readability else None,
        "novelty_counts": novelty_counts,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("responses_template.json")
    print(json.dumps(analyze_responses(target), indent=2))

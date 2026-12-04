"""Validated response analyzer for Phase 8B fan study (JSON or CSV input)."""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any

VALID_EXAMPLE_IDS = ("EX01", "EX02", "EX03", "EX04", "EX05")
VALID_COMPREHENSION_SCORES = {0.0, 0.5, 1.0}
VALID_NOVELTY = {"Yes", "Somewhat", "No"}
VALID_WINDOW_FIT = {"Yes", "Unsure", "No"}


def _load_participants(responses_path: Path) -> list[dict[str, Any]]:
    if responses_path.suffix.lower() == ".csv":
        by_pid: dict[str, dict[str, Any]] = {}
        with responses_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                pid = (row.get("participant_id") or "").strip()
                if pid not in by_pid:
                    consent_raw = (row.get("consent_given") or "").strip().lower()
                    fam_raw = (row.get("tactical_familiarity") or "").strip()
                    by_pid[pid] = {
                        "participant_id": pid,
                        "consent_given": consent_raw in ("true", "yes", "1"),
                        "spectator_familiarity": {
                            "experience_level": (row.get("experience_level") or "").strip(),
                            "watch_frequency": (row.get("watch_frequency") or "").strip(),
                            "tactical_familiarity": int(fam_raw) if fam_raw.isdigit() else None,
                        },
                        "responses": [],
                    }
                item: dict[str, Any] = {"example_id": (row.get("example_id") or "").strip()}
                for str_k in ("pre_response", "post_response", "novelty", "fits_between_round_window", "feedback"):
                    if (row.get(str_k) or "").strip() != "":
                        item[str_k] = row[str_k].strip()
                for flt_k in ("pre_score", "post_score"):
                    raw = (row.get(flt_k) or "").strip()
                    if raw != "":
                        item[flt_k] = float(raw)
                for int_k in ("perceived_correctness", "readability", "usefulness"):
                    raw = (row.get(int_k) or "").strip()
                    if raw != "":
                        item[int_k] = int(raw)
                by_pid[pid]["responses"].append(item)
        return list(by_pid.values())

    data = json.loads(responses_path.read_text(encoding="utf-8"))
    return list(data.get("participants", []))


def validate_participants(participants: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_pids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()

    for idx, p in enumerate(participants):
        pid = str(p.get("participant_id") or "").strip()
        if not pid:
            errors.append(f"Participant index {idx} has empty participant_id.")
            continue
        if pid in seen_pids:
            errors.append(f"Duplicate participant_id: {pid!r}.")
        seen_pids.add(pid)

        if p.get("consent_given") is not True:
            errors.append(f"Participant {pid!r} lacks explicit consent_given=true.")

        fam = p.get("spectator_familiarity") or {}
        tfam = fam.get("tactical_familiarity")
        if tfam is not None and not (isinstance(tfam, int) and not isinstance(tfam, bool) and 1 <= tfam <= 5):
            errors.append(f"Participant {pid!r} has out-of-range tactical_familiarity: {tfam!r}.")

        for item in p.get("responses", []):
            ex_id = str(item.get("example_id") or "").strip()
            if ex_id not in VALID_EXAMPLE_IDS:
                errors.append(f"Participant {pid!r} submitted invalid example_id: {ex_id!r}.")
                continue
            pair = (pid, ex_id)
            if pair in seen_pairs:
                errors.append(f"Duplicate submission for participant {pid!r}, example {ex_id!r}.")
            seen_pairs.add(pair)

            for score_key in ("pre_score", "post_score"):
                if score_key in item and item[score_key] is not None:
                    val = float(item[score_key])
                    if val not in VALID_COMPREHENSION_SCORES:
                        errors.append(
                            f"Participant {pid!r} {ex_id!r} invalid {score_key}={val!r}; allowed {sorted(VALID_COMPREHENSION_SCORES)}."
                        )

            for rate_key in ("perceived_correctness", "readability", "usefulness"):
                if rate_key in item and item[rate_key] is not None:
                    rval = item[rate_key]
                    if not (isinstance(rval, int) and not isinstance(rval, bool) and 1 <= rval <= 5):
                        errors.append(
                            f"Participant {pid!r} {ex_id!r} out-of-range {rate_key}={rval!r}; expected integer 1..5."
                        )

            if "novelty" in item and item["novelty"] is not None:
                if item["novelty"] not in VALID_NOVELTY:
                    errors.append(f"Participant {pid!r} {ex_id!r} invalid novelty={item['novelty']!r}.")

            if "fits_between_round_window" in item and item["fits_between_round_window"] is not None:
                if item["fits_between_round_window"] not in VALID_WINDOW_FIT:
                    errors.append(
                        f"Participant {pid!r} {ex_id!r} invalid fits_between_round_window={item['fits_between_round_window']!r}."
                    )

    return errors


def analyze_responses(responses_path: Path) -> dict[str, Any]:
    participants = _load_participants(responses_path)
    if not participants:
        return {
            "study_status": "NOT_YET_EVALUATED",
            "participant_count": 0,
            "example_rating_count": 0,
            "expected_example_rating_count": 0,
            "missing_example_rating_count": 0,
            "message": "No human participant responses recorded yet.",
        }

    errors = validate_participants(participants)
    if errors:
        return {
            "study_status": "VALIDATION_FAILED",
            "participant_count": len(participants),
            "validation_errors": errors,
        }

    expected_rating_slots = len(participants) * len(VALID_EXAMPLE_IDS)
    actual_example_submissions = sum(len(p.get("responses", [])) for p in participants)
    missing_example_slots = expected_rating_slots - actual_example_submissions

    paired_pre: list[float] = []
    paired_post: list[float] = []
    paired_gains: list[float] = []
    usefulness: list[int] = []
    readability: list[int] = []
    perceived_correctness: list[int] = []
    novelty_counts = {"Yes": 0, "Somewhat": 0, "No": 0}
    window_fit_counts = {"Yes": 0, "Unsure": 0, "No": 0}
    per_participant: list[dict[str, Any]] = []

    missing_field_counts = {
        "pre_score": 0,
        "post_score": 0,
        "usefulness": 0,
        "readability": 0,
        "perceived_correctness": 0,
        "novelty": 0,
        "fits_between_round_window": 0,
    }

    for p in participants:
        p_pre: list[float] = []
        p_post: list[float] = []
        p_gains: list[float] = []
        p_use: list[int] = []
        submitted_ids = set()

        for item in p.get("responses", []):
            submitted_ids.add(item["example_id"])
            pre_v = item.get("pre_score")
            post_v = item.get("post_score")
            if pre_v is None:
                missing_field_counts["pre_score"] += 1
            if post_v is None:
                missing_field_counts["post_score"] += 1
            if pre_v is not None and post_v is not None:
                gain = float(post_v) - float(pre_v)
                paired_pre.append(float(pre_v))
                paired_post.append(float(post_v))
                paired_gains.append(gain)
                p_pre.append(float(pre_v))
                p_post.append(float(post_v))
                p_gains.append(gain)

            if item.get("usefulness") is not None:
                u = int(item["usefulness"])
                usefulness.append(u)
                p_use.append(u)
            else:
                missing_field_counts["usefulness"] += 1

            if item.get("readability") is not None:
                readability.append(int(item["readability"]))
            else:
                missing_field_counts["readability"] += 1

            if item.get("perceived_correctness") is not None:
                perceived_correctness.append(int(item["perceived_correctness"]))
            else:
                missing_field_counts["perceived_correctness"] += 1

            nov = item.get("novelty")
            if nov in novelty_counts:
                novelty_counts[nov] += 1
            else:
                missing_field_counts["novelty"] += 1

            wfit = item.get("fits_between_round_window")
            if wfit in window_fit_counts:
                window_fit_counts[wfit] += 1
            else:
                missing_field_counts["fits_between_round_window"] += 1

        missing_for_p = sorted(set(VALID_EXAMPLE_IDS) - submitted_ids)
        per_participant.append(
            {
                "participant_id": p["participant_id"],
                "examples_submitted": len(p.get("responses", [])),
                "missing_examples": missing_for_p,
                "paired_comprehension_count": len(p_gains),
                "pre_mean": round(statistics.mean(p_pre), 4) if p_pre else None,
                "post_mean": round(statistics.mean(p_post), 4) if p_post else None,
                "paired_gain_mean": round(statistics.mean(p_gains), 4) if p_gains else None,
                "usefulness_mean": round(statistics.mean(p_use), 4) if p_use else None,
            }
        )

    any_missing = missing_example_slots > 0 or any(v > 0 for v in missing_field_counts.values())
    status = "INCOMPLETE_RESPONSES" if any_missing else "EVALUATED_COMPLETE"

    return {
        "study_status": status,
        "participant_count": len(participants),
        "example_rating_count": actual_example_submissions,
        "expected_example_rating_count": expected_rating_slots,
        "missing_example_rating_count": missing_example_slots,
        "paired_pre_post_count": len(paired_gains),
        "missing_field_counts_on_submitted_rows": missing_field_counts,
        "paired_comprehension": {
            "pre_mean": round(statistics.mean(paired_pre), 4) if paired_pre else None,
            "post_mean": round(statistics.mean(paired_post), 4) if paired_post else None,
            "paired_gain_mean": round(statistics.mean(paired_gains), 4) if paired_gains else None,
        },
        "ratings": {
            "usefulness_n": len(usefulness),
            "usefulness_mean": round(statistics.mean(usefulness), 4) if usefulness else None,
            "usefulness_median": statistics.median(usefulness) if usefulness else None,
            "readability_n": len(readability),
            "readability_mean": round(statistics.mean(readability), 4) if readability else None,
            "readability_median": statistics.median(readability) if readability else None,
            "perceived_correctness_n": len(perceived_correctness),
            "perceived_correctness_mean": round(statistics.mean(perceived_correctness), 4)
            if perceived_correctness
            else None,
            "novelty_counts": novelty_counts,
            "between_round_window_fit_counts": window_fit_counts,
        },
        "per_participant_summary": per_participant,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("responses_template.json")
    result = analyze_responses(target)
    print(json.dumps(result, indent=2))
    if result["study_status"] == "VALIDATION_FAILED":
        sys.exit(2)

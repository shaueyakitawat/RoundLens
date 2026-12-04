"""Unit tests for Phase 8A evaluation metric calculations and ground-truth integrity checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.run_phase8a_evaluation import (
    compute_binary_metrics,
    count_sentences,
    count_words,
    verify_ground_truth_checksums,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_compute_binary_metrics_and_unevaluable_separation() -> None:
    metrics = compute_binary_metrics(tp=6, fp=0, tn=5, fn=0, unevaluable=1)
    assert metrics["evaluable_count"] == 11
    assert metrics["total_count"] == 12
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["f1"] == 1.0
    assert metrics["accuracy"] == 1.0
    assert metrics["evaluation_coverage"] == pytest.approx(0.9167, abs=1e-4)


def test_compute_binary_metrics_handles_zero_denominators() -> None:
    metrics = compute_binary_metrics(tp=0, fp=0, tn=0, fn=0, unevaluable=2)
    assert metrics["precision"] is None
    assert metrics["recall"] is None
    assert metrics["f1"] is None
    assert metrics["accuracy"] is None
    assert metrics["evaluation_coverage"] == 0.0


def test_word_and_sentence_counters() -> None:
    text = "Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 3. Citadel answered with 3 consecutive eliminations."
    assert count_words(text) == 18
    assert count_sentences(text) == 2


def test_verify_frozen_phase8a_ground_truth_checksums() -> None:
    manifest_path = REPO_ROOT / "evaluation" / "ground_truth" / "phase8a_manifest.json"
    info = verify_ground_truth_checksums(manifest_path)
    assert info["frozen_before_detector_run"] is True
    assert info["human_review"] == "NOT_REVIEWED"
    assert info["files"]["phase8a_synthetic_cases.json"]["verified"] is True
    assert info["files"]["phase8a_expected_labels.json"]["verified"] is True


def test_phase8a_reports_exist_and_stay_within_bounds() -> None:
    reports_dir = REPO_ROOT / "evaluation" / "reports"
    claim_audit = json.loads((reports_dir / "phase8a_claim_audit.json").read_text())
    assert claim_audit["audited_explanation_count"] == 11
    assert claim_audit["explanations_within_40_words"] == 11
    assert claim_audit["explanations_within_2_sentences"] == 11

    coverage = json.loads((reports_dir / "phase8a_explanation_coverage.json").read_text())
    assert coverage["total_registered_rounds"] == 18
    assert coverage["ready_ai_narrative_plan"] == 11
    assert coverage["silent_normal_round"] == 6
    assert coverage["abstained"] == 1

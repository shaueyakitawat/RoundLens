"""Unit tests for canonical normalization, clocks, event mapping, adapters, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

from app.normalization.grid_open_access import GridOpenAccessNormalizer
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.capabilities import CapabilityStatus
from app.schemas.events import CanonicalEventType, EventCategory
from scripts.normalize_match import main as normalize_main

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_synth_bundle() -> dict:
    return json.loads((FIXTURES_DIR / "synthetic_match_bundle.json").read_text(encoding="utf-8"))


def test_deterministic_ids_and_simultaneous_ordering() -> None:
    bundle = _load_synth_bundle()
    norm = VctHackathonNormalizer()
    m1, _ = norm.normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    m2, _ = norm.normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    assert m1.model_dump() == m2.model_dump()
    rnd = m1.maps[0].rounds[0]
    assert rnd.round_number == 1
    # Simultaneous events at 140.000s (seq 15 KILL before seq 16 SPIKE_PLANTED) preserve sequenceNumber order.
    kill_ev = next(e for e in rnd.events if e.event_type == CanonicalEventType.KILL and e.event_category == EventCategory.COMPETITIVE)
    plant_ev = next(e for e in rnd.events if e.event_type == CanonicalEventType.SPIKE_PLANTED)
    assert kill_ev.elapsed_seconds == plant_ev.elapsed_seconds == 40.0
    assert kill_ev.source_sequence_number == 15
    assert plant_ev.source_sequence_number == 16
    assert kill_ev.sequence_index < plant_ev.sequence_index


def test_duplicate_unknown_missing_timestamp_invalid_player_and_incomplete_round() -> None:
    bundle = _load_synth_bundle()
    events = list(bundle["games"]["val:synth-game-1"])
    # Remove roundDecided & roundEnded to make round incomplete, add duplicate seq, unknown event, missing ts, invalid player kill.
    events = [e for e in events if "roundDecided" not in e and "roundEnded" not in e]
    dup_event = dict(events[-2])  # duplicate seq 15
    unknown_event = {
        "platformGameId": "val:synth-game-1",
        "metadata": {"sequenceNumber": 25, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
        "unexpectedCustomEvent": {"foo": "bar"},
    }
    invalid_kill = {
        "platformGameId": "val:synth-game-1",
        "metadata": {"sequenceNumber": 26, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
        "playerDied": {"killerId": {"value": 999}, "deceasedId": {"value": 888}},
    }
    events.extend([dup_event, unknown_event, invalid_kill])
    bundle["games"]["val:synth-game-1"] = events

    match, _ = VctHackathonNormalizer().normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    rnd = match.maps[0].rounds[0]
    codes = {i.issue_code for i in rnd.data_quality_issues}
    assert not rnd.is_complete
    assert "DUPLICATE_EVENT" in codes
    assert "UNKNOWN_EVENT_TYPE" in codes
    assert "INCOMPLETE_ROUND" in codes
    assert rnd.capabilities.reliable_timestamps == CapabilityStatus.PARTIAL
    assert rnd.capabilities.verified_round_outcomes == CapabilityStatus.MISSING
    assert any(e.event_type == CanonicalEventType.UNKNOWN for e in rnd.events)
    assert any(e.elapsed_seconds is None for e in rnd.events)
    invalid_ev = next(e for e in rnd.events if e.source_sequence_number == 26)
    assert invalid_ev.actor_player_id is None and invalid_ev.target_player_id is None


def test_grid_open_access_adapter_isolation() -> None:
    payload = json.loads((FIXTURES_DIR / "synthetic_grid_series_state.json").read_text(encoding="utf-8"))
    match = GridOpenAccessNormalizer().normalize(payload)
    assert match.match_id == "grid:SYNTH_GRID_1"
    rnd = match.maps[0].rounds[0]
    assert rnd.capabilities.ordered_kills == CapabilityStatus.MISSING
    assert rnd.capabilities.starting_team_equipment_values == CapabilityStatus.MISSING
    assert rnd.capabilities.verified_round_outcomes == CapabilityStatus.VERIFIED


def test_normalize_cli_synthetic_fixture_and_error_exit(tmp_path: Path) -> None:
    out_dir = tmp_path / "processed"
    code = normalize_main([
        "--source", "vct_hackathon",
        "--fixture", str(FIXTURES_DIR / "synthetic_match_bundle.json"),
        "--output-dir", str(out_dir),
    ])
    assert code == 0
    assert (out_dir / "match_SYNTH_M1.normalized.json").exists()
    assert (out_dir / "match_SYNTH_M1.round_states.json").exists()
    assert (out_dir / "match_SYNTH_M1.quality_report.json").exists()

    bad_code = normalize_main(["--source", "vct_hackathon"])
    assert bad_code == 2

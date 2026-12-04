"""Minimal acquisition and manifest tests for Phase 1 ingestion."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import httpx
import pytest

from app.ingestion.vct_hackathon import (
    DataValidationError,
    MatchNotFoundError,
    SourceFetchError,
    acquire_match_data,
    inspect_game_coverage,
    load_gzip_json,
)
from scripts.fetch_match import main as fetch_match_main


def _gz(obj: object) -> bytes:
    """Serialize an object to gzip-compressed JSON bytes."""
    return gzip.compress(json.dumps(obj).encode("utf-8"))


def _synthetic_source_bundle() -> dict[str, bytes]:
    """Labelled synthetic fixture mirroring VCT Hackathon S3 schema for deterministic testing."""
    tournaments = [{"id": "T1", "name": "synthetic_vct_test"}]
    teams = [
        {"id": "TEAM_A", "name": "Alpha"},
        {"id": "TEAM_B", "name": "Bravo"},
    ]
    players = [{"id": f"P{i}", "handle": f"Player{i}"} for i in range(1, 11)]
    mappings = [
        {
            "platformGameId": "val:test-game-1",
            "matchId": "M1",
            "esportsGameId": "G1",
            "tournamentId": "T1",
            "teamMapping": {"19": "TEAM_A", "20": "TEAM_B"},
            "participantMapping": {str(i): f"P{i}" for i in range(1, 11)},
        }
    ]
    events = [
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 1, "currentGamePhase": {"phase": "PREGAME", "roundNumber": 0}},
            "configuration": {
                "selectedMap": {"fallback": {"displayName": "Port"}},
                "teams": [
                    {"teamId": {"value": 19}, "playersInTeam": [{"value": i} for i in range(1, 6)]},
                    {"teamId": {"value": 20}, "playersInTeam": [{"value": i} for i in range(6, 11)]},
                ],
            },
        },
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 2, "eventTime": {"omittingPauses": "10.0s"}, "currentGamePhase": {"phase": "ROUND_STARTING", "roundNumber": 0}},
            "roundStarted": {
                "roundNumber": 1,
                "spikeMode": {"attackingTeam": {"value": 19}, "defendingTeam": {"value": 20}},
            },
        },
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 3, "eventTime": {"omittingPauses": "20.0s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
            "snapshot": {
                "players": [
                    {
                        "playerId": {"value": i},
                        "aliveState": {"armor": 50 if i <= 5 else 0},
                        "inventory": [{"displayName": "Vandal" if i <= 5 else "Classic", "guid": f"GUID_{1 if i <= 5 else 2}"}],
                    }
                    for i in range(1, 11)
                ]
            },
        },
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 4, "eventTime": {"omittingPauses": "35.0s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
            "playerDied": {
                "killerId": {"value": 6},
                "deceasedId": {"value": 1},
                "weapon": {"fallback": {"guid": "GUID_2"}},
            },
        },
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 5, "eventTime": {"omittingPauses": "40.0s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
            "roundDecided": {
                "result": {
                    "roundNumber": 1,
                    "winningTeam": {"value": 20},
                    "spikeModeResult": {"attackingTeam": {"value": 19}, "defendingTeam": {"value": 20}, "cause": "ELIMINATION"},
                }
            },
        },
        {
            "platformGameId": "val:test-game-1",
            "metadata": {"sequenceNumber": 6, "eventTime": {"omittingPauses": "45.0s"}, "currentGamePhase": {"phase": "ROUND_ENDING", "roundNumber": 0}},
            "roundEnded": {"roundNumber": 1},
        },
    ]
    return {
        "tournaments.json.gz": _gz(tournaments),
        "teams.json.gz": _gz(teams),
        "players.json.gz": _gz(players),
        "mapping_data_v2.json.gz": _gz(mappings),
        "val:test-game-1.json.gz": _gz(events),
    }


def _mock_client(bundle: dict[str, bytes], *, fail_on: str | None = None, empty_on: str | None = None) -> httpx.Client:
    """Create an httpx.Client backed by MockTransport for deterministic tests."""
    def handler(request: httpx.Request) -> httpx.Response:
        fname = request.url.path.split("/")[-1]
        if fail_on and fname == fail_on:
            return httpx.Response(503, text="Service Unavailable")
        if empty_on and fname == empty_on:
            return httpx.Response(200, content=b"")
        if fname in bundle:
            return httpx.Response(200, content=bundle[fname])
        return httpx.Response(404, text="Not Found")

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_acquire_match_data_success_and_cache_reuse(tmp_path: Path) -> None:
    bundle = _synthetic_source_bundle()
    raw_dir = tmp_path / "raw"
    meta_dir = tmp_path / "metadata"

    with _mock_client(bundle) as client:
        res1 = acquire_match_data(
            match_id="M1",
            raw_dir=raw_dir,
            metadata_dir=meta_dir,
            client=client,
        )

    assert res1["verified_round_count"] == 1
    assert len(res1["downloaded_files"]) == 5
    assert len(res1["skipped_cached_files"]) == 0
    assert (meta_dir / "provenance.json").exists()
    assert (meta_dir / "capabilities.json").exists()
    assert (meta_dir / "coverage_summary.json").exists()

    capabilities = json.loads((meta_dir / "capabilities.json").read_text(encoding="utf-8"))
    assert capabilities["supported_triggers"] == ["ADVANTAGE_REVERSAL", "CLUTCH", "ECONOMY_UPSET"]
    assert capabilities["capabilities"]["ordered_kills"] is True

    # Second run reuses local raw cache without re-downloading.
    with _mock_client(bundle, fail_on="val:test-game-1.json.gz") as client:
        res2 = acquire_match_data(
            match_id="M1",
            raw_dir=raw_dir,
            metadata_dir=meta_dir,
            client=client,
        )
    assert len(res2["downloaded_files"]) == 0
    assert len(res2["skipped_cached_files"]) == 5


def test_invalid_match_identifier_raises(tmp_path: Path) -> None:
    bundle = _synthetic_source_bundle()
    with _mock_client(bundle) as client:
        with pytest.raises(MatchNotFoundError):
            acquire_match_data(
                match_id="NONEXISTENT",
                raw_dir=tmp_path / "raw",
                metadata_dir=tmp_path / "metadata",
                client=client,
            )


def test_network_error_raises_source_fetch_error(tmp_path: Path) -> None:
    bundle = _synthetic_source_bundle()
    with _mock_client(bundle, fail_on="tournaments.json.gz") as client:
        with pytest.raises(SourceFetchError, match="503"):
            acquire_match_data(
                match_id="M1",
                raw_dir=tmp_path / "raw",
                metadata_dir=tmp_path / "metadata",
                client=client,
            )


def test_empty_response_raises_validation_error(tmp_path: Path) -> None:
    bundle = _synthetic_source_bundle()
    with _mock_client(bundle, empty_on="teams.json.gz") as client:
        with pytest.raises(DataValidationError, match="Empty response"):
            acquire_match_data(
                match_id="M1",
                raw_dir=tmp_path / "raw",
                metadata_dir=tmp_path / "metadata",
                client=client,
            )


def test_corrupt_local_gzip_raises(tmp_path: Path) -> None:
    corrupt = tmp_path / "bad.json.gz"
    corrupt.write_bytes(b"not-a-valid-gzip-stream")
    with pytest.raises(DataValidationError, match="Corrupt"):
        load_gzip_json(corrupt)


def test_missing_required_mapping_fields_raises() -> None:
    with pytest.raises(DataValidationError, match="missing required fields"):
        inspect_game_coverage(
            events=[{"configuration": {"teams": []}}],
            mapping_entry={"platformGameId": "val:1"},
            teams_by_id={},
            players_by_id={},
        )


def test_cli_returns_nonzero_without_target_args(capsys: pytest.CaptureFixture[str]) -> None:
    code = fetch_match_main([])
    assert code == 2
    assert "specify --match-id" in capsys.readouterr().err

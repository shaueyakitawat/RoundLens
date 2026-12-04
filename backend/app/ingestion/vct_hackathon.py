"""Reproducible ingestion and inspection for the VCT Hackathon S3 public dataset."""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path
from typing import Any

import httpx

DEFAULT_BASE_URL = "https://vcthackathon-data.s3.us-west-2.amazonaws.com"
ESPORTS_FILES = (
    "tournaments.json.gz",
    "teams.json.gz",
    "players.json.gz",
    "mapping_data_v2.json.gz",
)

# Episode 8 / Patch 8.07 VALORANT primary/secondary weapon credit prices used for
# preliminary inspection. Utility/ability charges are excluded when unpriced here.
WEAPON_PRICES_PATCH_8_07: dict[str, int] = {
    "Classic": 0,
    "Shorty": 300,
    "Frenzy": 450,
    "Ghost": 500,
    "Sheriff": 800,
    "Stinger": 1100,
    "Spectre": 1600,
    "Bucky": 850,
    "Judge": 1850,
    "Bulldog": 2050,
    "Guardian": 2250,
    "Phantom": 2900,
    "Vandal": 2900,
    "Marshal": 950,
    "Outlaw": 2400,
    "Operator": 4700,
    "Ares": 1600,
    "Odin": 3200,
    "Melee": 0,
}

# Non-weapon inventory entries that appear in snapshots and carry 0 equipment value.
IGNORED_INVENTORY_ITEMS = {"SPIKE"}

# Verified shield tier to credit cost mapping (25 = Light Shield 400, 50 = Heavy Shield 1000).
ARMOR_PRICES: dict[int, int] = {0: 0, 25: 400, 50: 1000}


class IngestionError(Exception):
    """Base error for data acquisition and verification failures."""


class SourceFetchError(IngestionError):
    """Raised when an upstream HTTP fetch fails or returns an invalid status."""


class DataValidationError(IngestionError):
    """Raised when retrieved archive/JSON records are empty, corrupt, or missing fields."""


class MatchNotFoundError(IngestionError):
    """Raised when requested match or game identifiers do not exist in source mappings."""


def _sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest for a local file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_if_needed(
    client: httpx.Client,
    url: str,
    dest: Path,
    *,
    force: bool = False,
    throttle_seconds: float = 0.15,
) -> tuple[Path, bool]:
    """Download URL to dest unless already cached locally and force is False."""
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest, False

    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        response = client.get(url)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise SourceFetchError(
            f"HTTP {exc.response.status_code} while fetching {url}"
        ) from exc
    except httpx.HTTPError as exc:
        raise SourceFetchError(f"Network error while fetching {url}: {exc}") from exc

    if not response.content:
        raise DataValidationError(f"Empty response body received from {url}")

    dest.write_bytes(response.content)
    if throttle_seconds > 0:
        time.sleep(throttle_seconds)
    return dest, True


def load_gzip_json(path: Path) -> Any:
    """Decompress and parse a gzip-compressed JSON file."""
    if not path.exists():
        raise DataValidationError(f"Missing expected file: {path}")
    raw_bytes = path.read_bytes()
    if not raw_bytes:
        raise DataValidationError(f"Empty archive file: {path}")
    try:
        decompressed = gzip.decompress(raw_bytes)
        payload = json.loads(decompressed)
    except (OSError, EOFError, json.JSONDecodeError) as exc:
        raise DataValidationError(f"Corrupt gzip/JSON payload in {path}: {exc}") from exc
    if not payload:
        raise DataValidationError(f"Parsed JSON payload is empty in {path}")
    return payload


def _validate_mapping_entry(entry: dict[str, Any]) -> None:
    """Ensure required mapping fields are present before indexing."""
    required = ("platformGameId", "matchId", "esportsGameId", "tournamentId", "teamMapping", "participantMapping")
    missing = [key for key in required if key not in entry or not entry[key]]
    if missing:
        raise DataValidationError(f"Mapping record missing required fields: {missing}")


def _resolve_target_mappings(
    mappings: list[dict[str, Any]],
    *,
    match_id: str | None,
    platform_game_ids: list[str] | None,
) -> list[dict[str, Any]]:
    """Select and validate target map records by matchId and/or platformGameId."""
    if not isinstance(mappings, list):
        raise DataValidationError("mapping_data_v2 payload must be a JSON list")

    selected: list[dict[str, Any]] = []
    wanted_games = set(platform_game_ids or [])
    for entry in mappings:
        if not isinstance(entry, dict):
            continue
        gid = entry.get("platformGameId")
        mid = entry.get("matchId")
        if wanted_games and gid in wanted_games:
            if match_id and mid != match_id:
                continue
            _validate_mapping_entry(entry)
            selected.append(entry)
        elif not wanted_games and match_id and mid == match_id:
            _validate_mapping_entry(entry)
            selected.append(entry)

    if not selected:
        raise MatchNotFoundError(
            f"No mapping records matched match_id={match_id!r}, platform_game_ids={platform_game_ids!r}"
        )
    if wanted_games:
        found_gids = {entry["platformGameId"] for entry in selected}
        missing_gids = sorted(wanted_games - found_gids)
        if missing_gids:
            raise MatchNotFoundError(f"Requested platform_game_ids not found: {missing_gids}")
    return selected


def _build_guid_lookup(events: list[dict[str, Any]]) -> dict[str, str]:
    """Extract observed weapon GUID -> displayName pairs from snapshot inventories."""
    guid_map: dict[str, str] = {}
    for event in events:
        snapshot = event.get("snapshot")
        if not snapshot:
            continue
        for player in snapshot.get("players", []):
            for item in player.get("inventory", []):
                guid = item.get("guid")
                name = item.get("displayName")
                if guid and name:
                    guid_map[guid] = name
    return guid_map


def _parse_seconds(event: dict[str, Any]) -> float | None:
    """Parse omittingPauses server eventTime string (e.g. '161.752s') to float seconds."""
    time_str = event.get("metadata", {}).get("eventTime", {}).get("omittingPauses")
    if isinstance(time_str, str) and time_str.endswith("s"):
        try:
            return float(time_str[:-1])
        except ValueError:
            return None
    return None


def _compute_snapshot_equipment(
    snapshot: dict[str, Any] | None,
    player_team: dict[int, int],
) -> tuple[dict[int, int] | None, list[str]]:
    """Compute weapon+armor starting equipment values from an IN_ROUND snapshot."""
    if not snapshot:
        return None, ["missing_in_round_snapshot"]

    totals: dict[int, int] = {}
    notes: list[str] = []
    for pl in snapshot.get("players", []):
        pid = pl.get("playerId", {}).get("value")
        tid = player_team.get(pid)
        if tid is None:
            continue
        totals.setdefault(tid, 0)
        for item in pl.get("inventory", []):
            name = item.get("displayName")
            if not name or name in IGNORED_INVENTORY_ITEMS:
                continue
            if name not in WEAPON_PRICES_PATCH_8_07:
                notes.append(f"unpriced_weapon:{name}")
            else:
                totals[tid] += WEAPON_PRICES_PATCH_8_07[name]
        armor_val = pl.get("aliveState", {}).get("armor")
        if isinstance(armor_val, (int, float)):
            armor_int = int(round(armor_val))
            if armor_int in ARMOR_PRICES:
                totals[tid] += ARMOR_PRICES[armor_int]
            elif isinstance(armor_val, float):
                # Damaged shield carried over or chip damage in snapshot; preserve note without guessing original tier.
                notes.append(f"damaged_float_armor:{armor_val:.2f}")
            else:
                notes.append(f"nonstandard_armor_value:{armor_val}")
        elif armor_val is not None:
            notes.append(f"unexpected_armor_type:{type(armor_val).__name__}")

    if len(totals) != 2:
        notes.append("incomplete_team_snapshot")
        return None, notes
    return totals, notes


def inspect_game_coverage(
    events: list[dict[str, Any]],
    mapping_entry: dict[str, Any],
    teams_by_id: dict[str, dict[str, Any]],
    players_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Inspect an actual game event stream and summarize verified fields and round coverage."""
    if not isinstance(events, list) or not events:
        raise DataValidationError("Game events payload must be a non-empty list")

    _validate_mapping_entry(mapping_entry)
    guid_map = _build_guid_lookup(events)

    map_name: str | None = None
    player_team: dict[int, int] = {}
    for event in events:
        cfg = event.get("configuration")
        if cfg:
            map_name = cfg.get("selectedMap", {}).get("fallback", {}).get("displayName")
            for team_obj in cfg.get("teams", []):
                tid = team_obj.get("teamId", {}).get("value")
                for p_ref in team_obj.get("playersInTeam", []):
                    player_team[p_ref["value"]] = tid
            if player_team:
                break

    if len(player_team) != 10:
        raise DataValidationError(
            f"Expected 10 players in configuration for {mapping_entry['platformGameId']}, found {len(player_team)}"
        )

    team_names = {
        int(local_tid): teams_by_id.get(esports_tid, {}).get("name", esports_tid)
        for local_tid, esports_tid in mapping_entry["teamMapping"].items()
    }
    player_names = {
        int(local_pid): players_by_id.get(esports_pid, {}).get("handle", "").strip() or esports_pid
        for local_pid, esports_pid in mapping_entry["participantMapping"].items()
    }

    event_type_counts: dict[str, int] = {}
    rounds: dict[int, dict[str, Any]] = {}
    current_round: int | None = None
    phase_round_mismatch_count = 0

    for event in events:
        payload_keys = [k for k in event if k not in ("metadata", "platformGameId")]
        for k in payload_keys:
            event_type_counts[k] = event_type_counts.get(k, 0) + 1

        if "roundStarted" in event:
            rn = event["roundStarted"].get("roundNumber")
            if not isinstance(rn, int):
                raise DataValidationError("roundStarted missing integer roundNumber")
            current_round = rn
            rounds[rn] = {
                "round_number": rn,
                "attacking_team_id": event["roundStarted"].get("spikeMode", {}).get("attackingTeam", {}).get("value"),
                "defending_team_id": event["roundStarted"].get("spikeMode", {}).get("defendingTeam", {}).get("value"),
                "events": [],
                "in_round_snapshot": None,
            }

        if current_round is not None:
            rounds[current_round]["events"].append(event)
            gp = event.get("metadata", {}).get("currentGamePhase", {})
            if gp.get("roundNumber") is not None and gp.get("roundNumber") != current_round:
                phase_round_mismatch_count += 1
            if "snapshot" in event and rounds[current_round]["in_round_snapshot"] is None:
                if gp.get("phase") == "IN_ROUND":
                    rounds[current_round]["in_round_snapshot"] = event["snapshot"]

        if "roundEnded" in event:
            current_round = None

    if not rounds:
        raise DataValidationError(f"No roundStarted events found in {mapping_entry['platformGameId']}")

    round_summaries: list[dict[str, Any]] = []
    for rn in sorted(rounds):
        r = rounds[rn]
        decided = [e["roundDecided"] for e in r["events"] if "roundDecided" in e]
        winner_tid = decided[0]["result"]["winningTeam"]["value"] if decided else None
        cause = decided[0]["result"]["spikeModeResult"]["cause"] if decided else None

        equip_totals, equip_notes = _compute_snapshot_equipment(r["in_round_snapshot"], player_team)
        alive: dict[int, set[int]] = {
            tid: {pid for pid, ptid in player_team.items() if ptid == tid}
            for tid in team_names
        }

        max_loser_lead = 0
        min_winner_1v_n: int | None = None
        kills_count = 0
        weapons_known = 0
        downed_count = 0
        recovered_count = 0
        revived_count = 0
        spike_planted = False
        spike_defuse_started = False

        for ev in r["events"]:
            if "spikePlantCompleted" in ev:
                spike_planted = True
            if "spikeDefuseStarted" in ev:
                spike_defuse_started = True
            if "playerDowned" in ev:
                downed_count += 1
            if "playerRecovered" in ev:
                recovered_count += 1
            if "playerRevived" in ev:
                revived_count += 1
                rev_id = ev["playerRevived"].get("revivedId", {}).get("value")
                if rev_id in player_team:
                    alive[player_team[rev_id]].add(rev_id)
            if "playerDied" in ev:
                kills_count += 1
                pd = ev["playerDied"]
                victim_id = pd.get("deceasedId", {}).get("value")
                w_guid = pd.get("weapon", {}).get("fallback", {}).get("guid")
                if w_guid and w_guid in guid_map:
                    weapons_known += 1
                if victim_id in player_team:
                    alive[player_team[victim_id]].discard(victim_id)
                if winner_tid in alive:
                    loser_tid = next(t for t in alive if t != winner_tid)
                    w_alive = len(alive[winner_tid])
                    l_alive = len(alive[loser_tid])
                    if w_alive > 0 and l_alive > 0:
                        max_loser_lead = max(max_loser_lead, l_alive - w_alive)
                        if w_alive == 1 and l_alive >= 2:
                            if min_winner_1v_n is None or l_alive > min_winner_1v_n:
                                min_winner_1v_n = l_alive

        equip_ratio: float | None = None
        if equip_totals and winner_tid in equip_totals:
            loser_tid = next(t for t in equip_totals if t != winner_tid)
            if equip_totals[loser_tid] > 0:
                equip_ratio = round(equip_totals[winner_tid] / equip_totals[loser_tid], 4)

        round_summaries.append(
            {
                "round_number": rn,
                "attacking_team": team_names.get(r["attacking_team_id"]),
                "winning_team": team_names.get(winner_tid),
                "cause": cause,
                "kills_count": kills_count,
                "weapons_resolved_count": weapons_known,
                "downed_count": downed_count,
                "recovered_count": recovered_count,
                "revived_count": revived_count,
                "spike_planted": spike_planted,
                "spike_defuse_started": spike_defuse_started,
                "weapon_armor_values_by_team": (
                    {team_names[k]: v for k, v in equip_totals.items()} if equip_totals else None
                ),
                "winner_to_loser_equip_ratio": equip_ratio,
                "preliminary_max_loser_alive_lead": max_loser_lead,
                "preliminary_winner_1v_n": min_winner_1v_n,
                "notes": equip_notes,
            }
        )

    return {
        "platform_game_id": mapping_entry["platformGameId"],
        "match_id": mapping_entry["matchId"],
        "esports_game_id": mapping_entry["esportsGameId"],
        "tournament_id": mapping_entry["tournamentId"],
        "map_codename": map_name,
        "teams": team_names,
        "players": {str(k): v for k, v in sorted(player_names.items())},
        "verified_round_count": len(round_summaries),
        "event_count": len(events),
        "event_type_counts": dict(sorted(event_type_counts.items())),
        "metadata_phase_round_mismatch_count": phase_round_mismatch_count,
        "rounds": round_summaries,
    }


def _build_manifests(
    *,
    base_url: str,
    league: str,
    year: int,
    raw_dir: Path,
    retrieved_at: str,
    tournaments_by_id: dict[str, dict[str, Any]],
    game_coverages: list[dict[str, Any]],
    file_hashes: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build machine-readable provenance and capability manifests from inspected records."""
    first = game_coverages[0]
    tournament = tournaments_by_id.get(first["tournament_id"], {})
    total_rounds = sum(g["verified_round_count"] for g in game_coverages)
    any_downed = any(
        r["downed_count"] > 0 for g in game_coverages for r in g["rounds"]
    )
    any_revived = any(
        r["revived_count"] > 0 for g in game_coverages for r in g["rounds"]
    )

    provenance = {
        "provider_name": "Riot Games / AWS VCT Hackathon 2024 Public S3 Archive",
        "source_url": f"{base_url}/{league}/",
        "dataset_id": f"vcthackathon-{league}-{year}",
        "match_metadata": {
            "match_id": first["match_id"],
            "tournament_id": first["tournament_id"],
            "tournament_name": tournament.get("name"),
            "teams": list(first["teams"].values()),
            "maps": [
                {
                    "platform_game_id": g["platform_game_id"],
                    "esports_game_id": g["esports_game_id"],
                    "map_codename": g["map_codename"],
                    "verified_round_count": g["verified_round_count"],
                }
                for g in game_coverages
            ],
        },
        "retrieved_at": retrieved_at,
        "retrieval_method": "HTTP GET gzipped JSON via backend/scripts/fetch_match.py",
        "dependency_versions": {
            "python": sys.version.split()[0],
            "httpx": importlib_metadata.version("httpx"),
        },
        "raw_file_sha256": file_hashes,
        "source_schema_version": "riot-tournament-server-telemetry-v1 (gameVersion observed in event metadata)",
        "attribution_requirements": (
            "Created under Riot Games' 'Legal Jibber Jabber' policy using assets owned by Riot Games. "
            "Riot Games does not endorse or sponsor this project."
        ),
        "usage_limitations": [
            "Public S3 bucket lacks an explicit open-data license file (e.g. CC-BY/MIT).",
            "2024 VCT Hackathon Devpost rules applied to the 2024 competition; ongoing free non-commercial use relies on Riot Legal Jibber Jabber.",
            "Do not redistribute raw telemetry archives publicly, use pro player photos, train models on image/video assets, or commercialize.",
            "External non-AWS LLM transmission post-hackathon requires human/policy confirmation and minimal derived facts.",
        ],
    }

    capabilities = {
        "dataset_id": f"vcthackathon-{league}-{year}",
        "source_provider": "Riot Games / AWS VCT Hackathon S3",
        "source_url": f"{base_url}/{league}/",
        "retrieved_at": retrieved_at,
        "verified_round_count": total_rounds,
        "capabilities": {
            "ordered_kills": True,
            "reliable_alive_states": True,
            "timestamps": True,
            "team_equipment_values": "DERIVED_WEAPON_PLUS_ARMOR",
            "individual_loadouts": "WEAPONS_AND_ARMOR_ONLY",
            "kill_weapons": True,
            "objective_events": True,
            "position_events": True,
            "ability_events": True,
            "resurrection_events": bool(any_revived or any_downed),
            "explicit_clutch_events": False,
        },
        "supported_triggers": [
            "ADVANTAGE_REVERSAL",
            "CLUTCH",
            "ECONOMY_UPSET",
        ],
        "unsupported_triggers": [],
        "limitations": [
            "metadata.currentGamePhase.roundNumber is 0-indexed while roundStarted.roundNumber is 1-indexed; boundary markers must govern round assignment.",
            "Starting equipment value derived from snapshot weapon + armor prices excludes utility/ability credit value unless verified.",
            "Explicit clutch labels are not emitted; clutches are derived deterministically from ordered kill/life-state reconstruction.",
            "playerDowned/playerRecovered events (e.g. KAY/O ULT) occur in telemetry and must be handled without double-counting deaths.",
            "Spike detonation self-kills (killerId == deceasedId with empty weapon GUID) can occur after DETONATE roundDecided.",
        ],
        "per_map_summary": [
            {
                "platform_game_id": g["platform_game_id"],
                "map_codename": g["map_codename"],
                "verified_round_count": g["verified_round_count"],
                "phase_round_mismatch_count": g["metadata_phase_round_mismatch_count"],
            }
            for g in game_coverages
        ],
        "permissions": {
            "local_processing": "PERMITTED_FOR_DEVELOPMENT",
            "local_caching": "PERMITTED_FOR_DEVELOPMENT",
            "public_display": "CONDITIONAL_LEGAL_JIBBER_JABBER_NONCOMMERCIAL_DERIVED_ONLY",
            "derived_data_publication": "CONDITIONAL_NO_RAW_REDISTRIBUTION",
            "external_ai_processing": "PENDING_HUMAN_CONFIRMATION",
        },
    }
    return provenance, capabilities


def acquire_match_data(
    *,
    match_id: str | None = None,
    platform_game_ids: list[str] | None = None,
    league: str = "vct-international",
    year: int = 2024,
    base_url: str = DEFAULT_BASE_URL,
    raw_dir: Path = Path("data/raw/vcthackathon"),
    metadata_dir: Path = Path("data/metadata"),
    force: bool = False,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Fetch esports metadata and game telemetry, then write manifests and coverage summary."""
    if not match_id and not platform_game_ids:
        raise ValueError("Provide match_id and/or platform_game_ids")

    own_client = client is None
    http = client or httpx.Client(follow_redirects=True, timeout=60.0)
    downloaded_files: list[str] = []
    skipped_files: list[str] = []
    file_hashes: dict[str, str] = {}

    try:
        for fname in ESPORTS_FILES:
            dest, did_dl = _download_if_needed(
                http,
                f"{base_url}/{league}/esports-data/{fname}",
                raw_dir / fname,
                force=force,
            )
            (downloaded_files if did_dl else skipped_files).append(str(dest))
            file_hashes[fname] = _sha256_file(dest)

        tournaments = load_gzip_json(raw_dir / "tournaments.json.gz")
        teams = load_gzip_json(raw_dir / "teams.json.gz")
        players = load_gzip_json(raw_dir / "players.json.gz")
        mappings = load_gzip_json(raw_dir / "mapping_data_v2.json.gz")

        tournaments_by_id = {t["id"]: t for t in tournaments if isinstance(t, dict) and "id" in t}
        teams_by_id = {t["id"]: t for t in teams if isinstance(t, dict) and "id" in t}
        players_by_id = {p["id"]: p for p in players if isinstance(p, dict) and "id" in p}

        target_mappings = _resolve_target_mappings(
            mappings, match_id=match_id, platform_game_ids=platform_game_ids
        )

        game_coverages: list[dict[str, Any]] = []
        for entry in target_mappings:
            gid = entry["platformGameId"]
            game_fname = f"{gid}.json.gz"
            dest, did_dl = _download_if_needed(
                http,
                f"{base_url}/{league}/games/{year}/{game_fname}",
                raw_dir / game_fname,
                force=force,
            )
            (downloaded_files if did_dl else skipped_files).append(str(dest))
            file_hashes[game_fname] = _sha256_file(dest)
            events = load_gzip_json(dest)
            game_coverages.append(
                inspect_game_coverage(events, entry, teams_by_id, players_by_id)
            )
    finally:
        if own_client:
            http.close()

    retrieved_at = datetime.now(timezone.utc).isoformat()
    provenance, capabilities = _build_manifests(
        base_url=base_url,
        league=league,
        year=year,
        raw_dir=raw_dir,
        retrieved_at=retrieved_at,
        tournaments_by_id=tournaments_by_id,
        game_coverages=game_coverages,
        file_hashes=file_hashes,
    )

    metadata_dir.mkdir(parents=True, exist_ok=True)
    restricted_meta_dir = raw_dir.parent / "restricted" / "metadata"
    restricted_meta_dir.mkdir(parents=True, exist_ok=True)

    provenance_path = metadata_dir / "provenance.json"
    capabilities_path = metadata_dir / "capabilities.json"
    coverage_path = metadata_dir / "coverage_summary.json"
    detailed_coverage_path = restricted_meta_dir / "coverage_summary_detailed.json"

    aggregate_games = [
        {
            "platform_game_id": g.get("platform_game_id"),
            "map_codename": g.get("map_codename"),
            "verified_round_count": g.get("verified_round_count"),
            "total_events": g.get("total_events"),
            "kills_with_weapon_count": g.get("kills_with_weapon_count"),
            "kills_missing_weapon_count": g.get("kills_missing_weapon_count"),
        }
        for g in game_coverages
    ]

    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    capabilities_path.write_text(json.dumps(capabilities, indent=2) + "\n", encoding="utf-8")
    coverage_path.write_text(
        json.dumps(
            {
                "scope": "AGGREGATE_DIAGNOSTICS_ONLY_NO_PER_ROUND_DERIVED_EVIDENCE",
                "retrieved_at": retrieved_at,
                "games": aggregate_games,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    detailed_coverage_path.write_text(
        json.dumps({"retrieved_at": retrieved_at, "games": game_coverages}, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "downloaded_files": downloaded_files,
        "skipped_cached_files": skipped_files,
        "provenance_path": str(provenance_path),
        "capabilities_path": str(capabilities_path),
        "coverage_path": str(coverage_path),
        "verified_round_count": capabilities["verified_round_count"],
        "games": game_coverages,
    }

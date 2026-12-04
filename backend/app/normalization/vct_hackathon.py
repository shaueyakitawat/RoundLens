"""Canonical normalizer for the Riot Games / AWS VCT Hackathon 2024 S3 dataset."""

from __future__ import annotations

import hashlib
from typing import Any

from app.engine.economy import build_player_loadout, build_team_equipment, resolve_patch_key
from app.schemas.capabilities import (
    CapabilityStatus,
    DataCapability,
    DataQualityIssue,
    IssueSeverity,
    SourceProvenance,
)
from app.schemas.equipment import LoadoutQualityStatus, PlayerLoadout, TeamEquipment
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.match import Map, Match, Player, Team
from app.schemas.round import Round

from .base import CANONICAL_SCHEMA_VERSION, MAP_CODENAME_TO_NAME, NormalizationError, stable_id, stable_short_hash
from .clock import normalize_event_clock, parse_duration_seconds
from .event_mapper import map_vct_hackathon_event, resolve_kill_weapon


class VctHackathonNormalizer:
    """Normalize local VCT Hackathon S3 match archives into canonical RoundLens schemas."""

    source_provider = "Riot Games / AWS VCT Hackathon 2024 Public S3 Archive"

    def normalize(
        self,
        *,
        match_id: str,
        tournaments: list[dict[str, Any]],
        teams: list[dict[str, Any]],
        players: list[dict[str, Any]],
        mappings: list[dict[str, Any]],
        raw_games_by_platform_id: dict[str, list[dict[str, Any]]],
        provenance_metadata: dict[str, Any] | None = None,
    ) -> tuple[Match, dict[str, dict[int, str]]]:
        """Normalize one match (across 1+ maps).

        Returns (Match, source_player_id_maps_by_canonical_map_id) for cross-validation.
        """
        tournaments_by_id = {str(t["id"]): t for t in tournaments if isinstance(t, dict) and "id" in t}
        teams_by_id = {str(t["id"]): t for t in teams if isinstance(t, dict) and "id" in t}
        players_by_id = {str(p["id"]): p for p in players if isinstance(p, dict) and "id" in p}

        selected_mappings = [
            m
            for m in mappings
            if isinstance(m, dict)
            and str(m.get("matchId")) == str(match_id)
            and m.get("platformGameId") in raw_games_by_platform_id
        ]
        if not selected_mappings:
            raise NormalizationError(f"No matching map telemetry found for match_id={match_id!r}")

        first_map = selected_mappings[0]
        tournament_id = str(first_map.get("tournamentId", ""))
        tournament_name = str(tournaments_by_id.get(tournament_id, {}).get("name") or tournament_id or "") or None

        # Derive deterministic canonical teams across the series.
        canonical_teams_by_esports_id: dict[str, Team] = {}
        for mapping_entry in selected_mappings:
            for esports_tid in (mapping_entry.get("teamMapping") or {}).values():
                es_str = str(esports_tid)
                if es_str not in canonical_teams_by_esports_id:
                    tmeta = teams_by_id.get(es_str, {})
                    canonical_teams_by_esports_id[es_str] = Team(
                        team_id=stable_id("team", es_str),
                        name=str(tmeta.get("name") or es_str),
                        short_name=tmeta.get("acronym"),
                        source_identifier=es_str,
                    )

        canonical_maps: list[Map] = []
        source_pid_maps: dict[str, dict[int, str]] = {}
        match_date: str | None = None
        schema_version = "riot-tournament-server-telemetry-v1"
        hasher = hashlib.sha256()

        for mapping_entry in selected_mappings:
            platform_gid = str(mapping_entry["platformGameId"])
            raw_events = raw_games_by_platform_id[platform_gid]
            if not raw_events:
                raise NormalizationError(f"Empty raw event list for {platform_gid}")

            first_meta = raw_events[0].get("metadata") or {}
            if match_date is None and isinstance(first_meta.get("wallTime"), str):
                match_date = str(first_meta["wallTime"])[:10]
            game_version = str(first_meta.get("gameVersion") or "")
            if game_version:
                schema_version = f"riot-telemetry-{game_version}"
            hasher.update(platform_gid.encode("utf-8"))
            hasher.update(str(len(raw_events)).encode("utf-8"))

            canonical_map, pid_map = self._normalize_map(
                mapping_entry=mapping_entry,
                raw_events=raw_events,
                canonical_teams_by_esports_id=canonical_teams_by_esports_id,
                players_by_id=players_by_id,
                game_version=game_version,
            )
            canonical_maps.append(canonical_map)
            source_pid_maps[canonical_map.map_id] = pid_map

        dataset_hash = (
            stable_short_hash("|".join(sorted((provenance_metadata or {}).get("raw_file_sha256", {}).values())), 16)
            if (provenance_metadata or {}).get("raw_file_sha256")
            else hasher.hexdigest()[:16]
        )
        source_url = str((provenance_metadata or {}).get("source_url") or "https://vcthackathon-data.s3.us-west-2.amazonaws.com/vct-international/")
        provenance = SourceProvenance(
            source_provider=self.source_provider,
            source_url=source_url,
            dataset_hash=dataset_hash,
            schema_version=schema_version,
            retrieved_at=(provenance_metadata or {}).get("retrieved_at"),
            attribution_notice=(provenance_metadata or {}).get("attribution_requirements"),
            permissions={"storage": "RESTRICTED_LOCAL_GITIGNORED", "external_ai": "PENDING_HUMAN_CONFIRMATION"},
            raw_source_files=(provenance_metadata or {}).get("raw_file_sha256") or {},
        )

        canonical_match = Match(
            canonical_schema_version=CANONICAL_SCHEMA_VERSION,
            match_id=stable_id("match", match_id),
            tournament_name=tournament_name,
            match_date=match_date,
            teams=list(canonical_teams_by_esports_id.values()),
            maps=canonical_maps,
            source_provider=self.source_provider,
            source_url=source_url,
            dataset_hash=dataset_hash,
            schema_version=schema_version,
            provenance=provenance,
        )
        return canonical_match, source_pid_maps

    def _normalize_map(
        self,
        *,
        mapping_entry: dict[str, Any],
        raw_events: list[dict[str, Any]],
        canonical_teams_by_esports_id: dict[str, Team],
        players_by_id: dict[str, dict[str, Any]],
        game_version: str,
    ) -> tuple[Map, dict[int, str]]:
        platform_gid = str(mapping_entry["platformGameId"])
        map_id = stable_id("map", platform_gid)
        team_mapping = {int(k): str(v) for k, v in mapping_entry["teamMapping"].items()}
        participant_mapping = {int(k): str(v) for k, v in mapping_entry["participantMapping"].items()}

        local_team_to_canonical = {
            local_tid: canonical_teams_by_esports_id[esports_tid].team_id
            for local_tid, esports_tid in team_mapping.items()
        }

        cfg = next((e["configuration"] for e in raw_events if "configuration" in e), None)
        if not cfg:
            raise NormalizationError(f"No configuration event found in {platform_gid}")

        codename = str((cfg.get("selectedMap") or {}).get("fallback", {}).get("displayName") or "Unknown")
        map_name = MAP_CODENAME_TO_NAME.get(codename, codename)

        local_player_to_team: dict[int, str] = {}
        for t_obj in cfg.get("teams") or []:
            ltid = int(t_obj["teamId"]["value"])
            ctid = local_team_to_canonical.get(ltid)
            if ctid:
                for p_ref in t_obj.get("playersInTeam") or []:
                    local_player_to_team[int(p_ref["value"])] = ctid

        cfg_players = {int(p["playerId"]["value"]): p for p in cfg.get("players") or [] if "playerId" in p}
        canonical_players: list[Player] = []
        local_pid_to_canonical: dict[int, str] = {}
        for local_pid in sorted(participant_mapping):
            esports_pid = participant_mapping[local_pid]
            pmeta = players_by_id.get(esports_pid, {})
            display_name = str(pmeta.get("handle") or cfg_players.get(local_pid, {}).get("displayName") or esports_pid).strip()
            ctid = local_player_to_team.get(local_pid, "")
            cpid = stable_id("player", esports_pid)
            local_pid_to_canonical[local_pid] = cpid
            canonical_players.append(
                Player(
                    player_id=cpid,
                    display_name=display_name,
                    team_id=ctid,
                    agent_name=None,
                    source_identifier=esports_pid,
                )
            )

        guid_lookup = self._collect_weapon_guids(raw_events)
        game_decided = next((e["gameDecided"] for e in reversed(raw_events) if "gameDecided" in e), None)

        # Partition rounds strictly by roundStarted -> roundEnded (or next roundStarted / gameDecided).
        raw_rounds: list[tuple[int, list[dict[str, Any]]]] = []
        cur_rn: int | None = None
        cur_buf: list[dict[str, Any]] = []
        for raw in raw_events:
            if "roundStarted" in raw:
                if cur_rn is not None and cur_buf:
                    raw_rounds.append((cur_rn, cur_buf))
                cur_rn = int(raw["roundStarted"]["roundNumber"])
                cur_buf = [raw]
                continue
            if cur_rn is not None:
                cur_buf.append(raw)
                if "roundEnded" in raw:
                    raw_rounds.append((cur_rn, cur_buf))
                    cur_rn = None
                    cur_buf = []
                elif "gameDecided" in raw:
                    raw_rounds.append((cur_rn, cur_buf))
                    cur_rn = None
                    cur_buf = []
        if cur_rn is not None and cur_buf:
            raw_rounds.append((cur_rn, cur_buf))

        # Order raw events inside each round deterministically by (sequenceNumber, original index).
        team_ids_ordered = [local_team_to_canonical[k] for k in sorted(local_team_to_canonical)]
        running_scores: dict[str, int] = {tid: 0 for tid in team_ids_ordered}
        patch_key = resolve_patch_key(game_version)

        completed_rounds_lookup: dict[int, dict[str, Any]] = {}
        if game_decided:
            for item in (game_decided.get("spikeMode") or {}).get("completedRounds") or []:
                completed_rounds_lookup[int(item["roundNumber"])] = item

        canonical_rounds: list[Round] = []
        for rn, r_events in raw_rounds:
            canonical_round = self._normalize_round(
                map_id=map_id,
                platform_gid=platform_gid,
                round_number=rn,
                raw_events=r_events,
                local_team_to_canonical=local_team_to_canonical,
                local_pid_to_canonical=local_pid_to_canonical,
                local_player_to_team=local_player_to_team,
                guid_lookup=guid_lookup,
                running_scores=running_scores,
                completed_summary=completed_rounds_lookup.get(rn),
                patch_key=patch_key,
            )
            running_scores = dict(canonical_round.score_after)
            canonical_rounds.append(canonical_round)

        final_score: dict[str, int] | None = None
        winner_team_id: str | None = None
        if game_decided:
            win_local = (game_decided.get("winningTeam") or {}).get("value")
            if isinstance(win_local, int):
                winner_team_id = local_team_to_canonical.get(win_local)
            final_score = dict(running_scores)

        return (
            Map(
                map_id=map_id,
                map_name=map_name,
                source_map_codename=codename,
                final_score=final_score,
                winner_team_id=winner_team_id,
                players=canonical_players,
                rounds=canonical_rounds,
                source_identifier=platform_gid,
            ),
            local_pid_to_canonical,
        )

    def _collect_weapon_guids(self, raw_events: list[dict[str, Any]]) -> dict[str, str]:
        guids: dict[str, str] = {}
        for ev in raw_events:
            snap = ev.get("snapshot")
            if not snap:
                continue
            for pl in snap.get("players") or []:
                for item in pl.get("inventory") or []:
                    guid = item.get("guid")
                    name = item.get("displayName")
                    if guid and name:
                        guids[str(guid)] = str(name)
        return guids

    def _select_starting_snapshot(
        self,
        raw_events: list[dict[str, Any]],
    ) -> tuple[dict[str, Any] | None, str]:
        """Select earliest IN_ROUND snapshot prior to combat, falling back to last ROUND_STARTING."""
        first_combat_seq: int | None = None
        last_buy_snap: dict[str, Any] | None = None
        first_in_round_snap: dict[str, Any] | None = None
        in_round_started = False

        for raw in raw_events:
            seq = int((raw.get("metadata") or {}).get("sequenceNumber", 0))
            if first_combat_seq is None and ("playerDied" in raw or "damageEvent" in raw):
                first_combat_seq = seq
            gp = (raw.get("metadata") or {}).get("currentGamePhase") or {}
            if "gamePhase" in raw and raw["gamePhase"].get("phase") == "IN_ROUND":
                in_round_started = True
            if "snapshot" in raw:
                if gp.get("phase") == "IN_ROUND" or in_round_started:
                    if first_in_round_snap is None and (first_combat_seq is None or seq < first_combat_seq):
                        first_in_round_snap = raw["snapshot"]
                        break
                elif gp.get("phase") == "ROUND_STARTING":
                    last_buy_snap = raw["snapshot"]

        if first_in_round_snap is not None:
            return first_in_round_snap, "earliest_in_round_snapshot_before_combat"
        if last_buy_snap is not None:
            return last_buy_snap, "fallback_last_round_starting_snapshot"
        return None, "missing_starting_snapshot"

    def _normalize_round(
        self,
        *,
        map_id: str,
        platform_gid: str,
        round_number: int,
        raw_events: list[dict[str, Any]],
        local_team_to_canonical: dict[int, str],
        local_pid_to_canonical: dict[int, str],
        local_player_to_team: dict[int, str],
        guid_lookup: dict[str, str],
        running_scores: dict[str, int],
        completed_summary: dict[str, Any] | None,
        patch_key: str | None,
    ) -> Round:
        round_id = stable_id("round", platform_gid, f"R{round_number:02d}")
        issues: list[DataQualityIssue] = []

        # Stable chronological sort by (sequenceNumber, arrival_index) + deduplicate identical sequenceNumbers.
        indexed_raw = list(enumerate(raw_events))
        indexed_raw.sort(key=lambda pair: (int((pair[1].get("metadata") or {}).get("sequenceNumber", pair[0])), pair[0]))

        rs = indexed_raw[0][1]["roundStarted"]
        spike_mode = rs.get("spikeMode") or {}
        atk_local = (spike_mode.get("attackingTeam") or {}).get("value")
        def_local = (spike_mode.get("defendingTeam") or {}).get("value")
        atk_tid = local_team_to_canonical.get(int(atk_local)) if atk_local is not None else None
        def_tid = local_team_to_canonical.get(int(def_local)) if def_local is not None else None

        round_start_sec = parse_duration_seconds(
            ((indexed_raw[0][1].get("metadata") or {}).get("eventTime") or {}).get("omittingPauses")
        )
        active_start_sec: float | None = None
        for _, raw in indexed_raw:
            if "gamePhase" in raw and (raw["gamePhase"] or {}).get("phase") == "IN_ROUND":
                active_start_sec = parse_duration_seconds(
                    ((raw.get("metadata") or {}).get("eventTime") or {}).get("omittingPauses")
                )
                break

        start_snap, snap_method = self._select_starting_snapshot(
            [raw for _, raw in indexed_raw]
        )
        loadouts: list[PlayerLoadout] = []
        if start_snap is not None:
            for pl in start_snap.get("players") or []:
                lpid = int((pl.get("playerId") or {}).get("value", -1))
                cpid = local_pid_to_canonical.get(lpid)
                ctid = local_player_to_team.get(lpid)
                if not cpid or not ctid:
                    continue
                items = [
                    (
                        item.get("guid"),
                        item.get("displayName"),
                        (item.get("slot") or {}).get("slot"),
                    )
                    for item in pl.get("inventory") or []
                ]
                armor_raw = (pl.get("aliveState") or {}).get("armor")
                loadout = build_player_loadout(
                    player_id=cpid,
                    team_id=ctid,
                    inventory_items=items,
                    armor_points=armor_raw,
                    patch_key=patch_key,
                )
                if loadout.data_quality_status in (LoadoutQualityStatus.UNCERTAIN, LoadoutQualityStatus.MISSING):
                    issues.append(
                        DataQualityIssue(
                            issue_code="INCOMPLETE_LOADOUT",
                            severity=IssueSeverity.WARNING,
                            affected_round=round_number,
                            explanation=f"Loadout uncertain/missing for {cpid}: {', '.join(loadout.notes)}",
                            affected_capabilities=["individual_loadouts", "starting_team_equipment_values"],
                        )
                    )
                loadouts.append(loadout)
        else:
            issues.append(
                DataQualityIssue(
                    issue_code="INCOMPLETE_LOADOUT",
                    severity=IssueSeverity.WARNING,
                    affected_round=round_number,
                    explanation="No starting snapshot found prior to combat",
                    affected_capabilities=["individual_loadouts", "starting_team_equipment_values"],
                )
            )

        team_equipment: dict[str, TeamEquipment] = {
            tid: build_team_equipment(team_id=tid, loadouts=loadouts)
            for tid in local_team_to_canonical.values()
        }

        events: list[Event] = []
        seen_seq: set[int] = set()
        post_active = False
        round_decided_seen = False
        winner_tid: str | None = None
        ending_reason: str | None = None
        has_missing_ts = False
        has_unknown_weapon = False
        has_unknown_event = False
        has_resurrection = False
        has_downed = False

        seq_idx = 0
        for _, raw in indexed_raw:
            meta = raw.get("metadata") or {}
            src_seq = meta.get("sequenceNumber")
            if isinstance(src_seq, int):
                if src_seq in seen_seq:
                    issues.append(
                        DataQualityIssue(
                            issue_code="DUPLICATE_EVENT",
                            severity=IssueSeverity.WARNING,
                            affected_round=round_number,
                            explanation=f"Skipped duplicate source sequenceNumber={src_seq}",
                            affected_capabilities=["ordered_kills"],
                        )
                    )
                    continue
                seen_seq.add(src_seq)

            mapped = map_vct_hackathon_event(raw)
            if mapped.is_cleanup:
                continue

            if mapped.canonical_type == CanonicalEventType.ROUND_ACTIVE_START:
                post_active = True

            clock = normalize_event_clock(
                meta,
                round_start_seconds=round_start_sec,
                active_start_seconds=active_start_sec,
                is_post_active_start=post_active,
            )
            if clock.elapsed_seconds is None:
                has_missing_ts = True
            if clock.inconsistent:
                issues.append(
                    DataQualityIssue(
                        issue_code="TIMESTAMP_INCONSISTENCY",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        explanation=f"Negative elapsed time at seq={src_seq} ({mapped.source_event_type})",
                        affected_capabilities=["reliable_timestamps"],
                    )
                )

            category = EventCategory.POST_DECISION if round_decided_seen else EventCategory.COMPETITIVE
            actor_pid: str | None = None
            target_pid: str | None = None
            actor_tid: str | None = None
            weapon_id: str | None = None
            weapon_name: str | None = None

            if mapped.canonical_type == CanonicalEventType.KILL:
                pd = raw["playerDied"]
                k_local = (pd.get("killerId") or {}).get("value")
                v_local = (pd.get("deceasedId") or {}).get("value")
                actor_pid = local_pid_to_canonical.get(int(k_local)) if k_local is not None else None
                target_pid = local_pid_to_canonical.get(int(v_local)) if v_local is not None else None
                actor_tid = local_player_to_team.get(int(k_local)) if k_local is not None else None
                weapon_id, weapon_name, kind = resolve_kill_weapon(pd, guid_lookup)
                if kind in ("UNKNOWN_WEAPON", "UNKNOWN") and category == EventCategory.COMPETITIVE:
                    has_unknown_weapon = True
                    issues.append(
                        DataQualityIssue(
                            issue_code="UNVERIFIED_WEAPON",
                            severity=IssueSeverity.INFO,
                            affected_round=round_number,
                            affected_event=stable_id("ev", platform_gid, f"R{round_number:02d}", src_seq or seq_idx),
                            explanation=f"Could not resolve weapon name for kill at seq={src_seq} (guid={weapon_id})",
                            affected_capabilities=["kill_weapons"],
                        )
                    )
            elif mapped.canonical_type == CanonicalEventType.PLAYER_REVIVED:
                has_resurrection = True
                pr = raw["playerRevived"]
                r_by = (pr.get("revivedById") or {}).get("value")
                r_id = (pr.get("revivedId") or {}).get("value")
                actor_pid = local_pid_to_canonical.get(int(r_by)) if r_by is not None else None
                target_pid = local_pid_to_canonical.get(int(r_id)) if r_id is not None else None
                actor_tid = local_player_to_team.get(int(r_by)) if r_by is not None else None
            elif mapped.canonical_type == CanonicalEventType.PLAYER_DOWNED:
                has_downed = True
                pdn = raw["playerDowned"]
                d_by = (pdn.get("downedById") or {}).get("value")
                d_id = (pdn.get("downedId") or {}).get("value")
                actor_pid = local_pid_to_canonical.get(int(d_by)) if d_by is not None else None
                target_pid = local_pid_to_canonical.get(int(d_id)) if d_id is not None else None
                actor_tid = local_player_to_team.get(int(d_by)) if d_by is not None else None
            elif mapped.canonical_type == CanonicalEventType.PLAYER_RECOVERED:
                has_downed = True
                prec = raw["playerRecovered"]
                rc_by = (prec.get("recoveredById") or {}).get("value")
                rc_id = (prec.get("recoveredId") or {}).get("value")
                actor_pid = local_pid_to_canonical.get(int(rc_by)) if rc_by is not None else None
                target_pid = local_pid_to_canonical.get(int(rc_id)) if rc_id is not None else None
                actor_tid = local_player_to_team.get(int(rc_by)) if rc_by is not None else None
            elif mapped.canonical_type in (
                CanonicalEventType.SPIKE_PLANT_STARTED,
                CanonicalEventType.SPIKE_PLANT_STOPPED,
                CanonicalEventType.SPIKE_PLANTED,
                CanonicalEventType.SPIKE_DEFUSE_STARTED,
                CanonicalEventType.SPIKE_DEFUSE_STOPPED,
                CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT,
            ):
                raw_payload_key = mapped.source_event_type
                pl_val = (raw.get(raw_payload_key) or {}).get("playerId", {}).get("value")
                if pl_val is not None:
                    actor_pid = local_pid_to_canonical.get(int(pl_val))
                    actor_tid = local_player_to_team.get(int(pl_val))
            elif mapped.canonical_type == CanonicalEventType.ROUND_DECIDED:
                round_decided_seen = True
                meta_ex = mapped.extra_metadata or {}
                w_src = meta_ex.get("winning_team_source_id")
                winner_tid = local_team_to_canonical.get(int(w_src)) if w_src is not None else None
                ending_reason = str(meta_ex.get("cause")) if meta_ex.get("cause") else None
            elif mapped.canonical_type == CanonicalEventType.UNKNOWN:
                if category == EventCategory.COMPETITIVE:
                    has_unknown_event = True
                issues.append(
                    DataQualityIssue(
                        issue_code="UNKNOWN_EVENT_TYPE",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        explanation=f"Unmapped source event {mapped.source_event_type!r} retained without altering state",
                        affected_capabilities=[],
                    )
                )

            ev_id = stable_id("ev", platform_gid, f"R{round_number:02d}", src_seq if src_seq is not None else seq_idx)
            ev_meta = dict(mapped.extra_metadata or {})
            ev_meta["raw_phase_round_number_0idx"] = (meta.get("currentGamePhase") or {}).get("roundNumber")

            events.append(
                Event(
                    event_id=ev_id,
                    round_id=round_id,
                    source_sequence_number=src_seq if isinstance(src_seq, int) else None,
                    sequence_index=seq_idx,
                    event_type=mapped.canonical_type,
                    event_category=category,
                    elapsed_seconds=clock.elapsed_seconds,
                    active_elapsed_seconds=clock.active_elapsed_seconds,
                    raw_event_time_seconds=clock.raw_omitting_pauses,
                    included_pauses_seconds=clock.raw_included_pauses,
                    wall_time=clock.wall_time,
                    actor_player_id=actor_pid,
                    target_player_id=target_pid,
                    actor_team_id=actor_tid,
                    weapon_id=weapon_id,
                    weapon_name=weapon_name,
                    spike_site=mapped.spike_site,
                    source_event_type=mapped.source_event_type,
                    source_reference=f"{platform_gid}#seq:{src_seq}",
                    metadata=ev_meta,
                )
            )
            seq_idx += 1

        is_complete = round_decided_seen and winner_tid is not None
        if not is_complete:
            issues.append(
                DataQualityIssue(
                    issue_code="INCOMPLETE_ROUND",
                    severity=IssueSeverity.ERROR,
                    affected_round=round_number,
                    explanation="Round missing ROUND_DECIDED or winner_team_id",
                    affected_capabilities=["verified_round_outcomes", "reliable_alive_states"],
                )
            )

        if completed_summary:
            sum_winner_local = (completed_summary.get("winningTeam") or {}).get("value")
            sum_winner = local_team_to_canonical.get(int(sum_winner_local)) if sum_winner_local is not None else None
            if sum_winner and winner_tid and sum_winner != winner_tid:
                issues.append(
                    DataQualityIssue(
                        issue_code="ROUND_WINNER_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        explanation=f"roundDecided winner {winner_tid} != gameDecided summary {sum_winner}",
                        affected_capabilities=["verified_round_outcomes"],
                    )
                )

        score_before = dict(running_scores)
        score_after = dict(running_scores)
        if winner_tid and winner_tid in score_after:
            score_after[winner_tid] += 1

        both_equip_eligible = all(te.comparison_eligible for te in team_equipment.values()) and len(team_equipment) == 2
        equip_cap = (
            CapabilityStatus.VERIFIED
            if both_equip_eligible and all(
                lo.data_quality_status == LoadoutQualityStatus.VERIFIED for lo in loadouts
            )
            else (CapabilityStatus.PARTIAL if both_equip_eligible else CapabilityStatus.UNRELIABLE)
        )

        capabilities = DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED if is_complete else CapabilityStatus.PARTIAL,
            reliable_player_identities=CapabilityStatus.VERIFIED if len(local_pid_to_canonical) == 10 else CapabilityStatus.PARTIAL,
            reliable_alive_states=CapabilityStatus.VERIFIED if is_complete else CapabilityStatus.PARTIAL,
            reliable_timestamps=CapabilityStatus.PARTIAL if has_missing_ts else CapabilityStatus.VERIFIED,
            starting_team_equipment_values=equip_cap,
            individual_loadouts=equip_cap,
            kill_weapons=CapabilityStatus.PARTIAL if has_unknown_weapon else CapabilityStatus.VERIFIED,
            objective_events=CapabilityStatus.VERIFIED if is_complete else CapabilityStatus.PARTIAL,
            resurrection_handling=CapabilityStatus.VERIFIED if has_resurrection else CapabilityStatus.NOT_EVALUATED,
            temporary_life_state_handling=CapabilityStatus.VERIFIED if has_downed else CapabilityStatus.NOT_EVALUATED,
            verified_round_outcomes=CapabilityStatus.VERIFIED if is_complete else CapabilityStatus.MISSING,
        )
        if has_unknown_event:
            capabilities.ordered_kills = CapabilityStatus.PARTIAL

        return Round(
            round_id=round_id,
            round_number=round_number,
            map_id=map_id,
            attacking_team_id=atk_tid,
            defending_team_id=def_tid,
            winner_team_id=winner_tid,
            score_before=score_before,
            score_after=score_after,
            start_loadouts=loadouts,
            team_equipment=team_equipment,
            events=events,
            ending_reason=ending_reason,
            capabilities=capabilities,
            data_quality_issues=issues,
            snapshot_selection_method=snap_method,
            is_complete=is_complete,
        )

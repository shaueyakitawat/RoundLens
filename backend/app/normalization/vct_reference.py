"""Normalization adapter for VCT Reference round-level aggregate DuckDB records."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.schemas.capabilities import (
    CapabilityStatus,
    DataCapability,
    DataQualityIssue,
    IssueSeverity,
    SourceProvenance,
)
from app.schemas.equipment import TeamEquipment, ValuationMethod
from app.schemas.match import Map, Match, Player, Team
from app.schemas.round import ExplicitClutchRecord, ExplicitMultiKillRecord, Round

VCT_REFERENCE_SCHEMA_VERSION = "vct_reference_duckdb_1.0.0"
VCT_REFERENCE_SOURCE_URL = "https://vct-reference.com/dataset"
VCT_REFERENCE_TERMS_URL = "https://vct-reference.com/terms"
VCT_REFERENCE_ATTRIBUTION = (
    "Data compiled from VCT Reference (https://vct-reference.com/dataset), created under "
    "Riot Games' Legal Jibber Jabber policy. Provided for non-commercial informational and "
    "entertainment review only; not for betting, gambling, fantasy sports, or financial use."
)

_OUTCOME_TO_ENDING_REASON: dict[str, str] = {
    "elimination": "ELIMINATION",
    "defuse": "DEFUSE",
    "bomb_detonated": "DETONATED",
    "time_expired": "TIME_EXPIRED",
}

_CLUTCH_OPPONENTS: dict[str, int] = {
    "clutch_1v1": 1,
    "clutch_1v2": 2,
    "clutch_1v3": 3,
    "clutch_1v4": 4,
    "clutch_1v5": 5,
}

_MULTIKILL_COUNTS: dict[str, int] = {
    "two_k": 2,
    "three_k": 3,
    "four_k": 4,
    "five_k": 5,
}


def extract_vct_reference_map_payload(
    duckdb_path: Path,
    *,
    match_id: str = "754730",
    game_id: str = "283266",
) -> dict[str, Any]:
    """Extract one verified single-map round-review bundle from local vct.duckdb (omitting raw VLR URLs)."""
    import duckdb  # Local optional analytics driver

    con = duckdb.connect(str(duckdb_path), read_only=True)
    try:
        meta_row = con.execute(
            """
            SELECT m.match_id, m.event, m.season, m.series_stage, m.series_round,
                   m.utc_timestamp, m.patch, m.team0_id, t0.team_name, m.team1_id, t1.team_name,
                   mp.game_id, mp.map_name, mp.score0, mp.score1,
                   mp.performance_available, mp.economy_available
            FROM matches m
            JOIN maps mp USING (match_id)
            JOIN teams t0 ON m.team0_id = t0.team_id
            JOIN teams t1 ON m.team1_id = t1.team_id
            WHERE m.match_id = ? AND mp.game_id = ?
            """,
            [match_id, game_id],
        ).fetchone()
        if meta_row is None:
            raise ValueError(f"Match/game ({match_id}, {game_id}) not found in {duckdb_path}.")

        players_rows = con.execute(
            """
            SELECT p.player_id, p.player_name, pm.team_idx, pm.agents,
                   pm.kills_all, pm.deaths_all, pm.assists_all
            FROM player_map pm
            JOIN players p USING (player_id)
            WHERE pm.match_id = ? AND pm.game_id = ?
            ORDER BY pm.team_idx, p.player_id
            """,
            [match_id, game_id],
        ).fetchall()

        rounds_rows = con.execute(
            """
            SELECT round_num, winner_team, side, outcome, loadout_t0, loadout_t1, bank_t0, bank_t1
            FROM rounds
            WHERE match_id = ? AND game_id = ?
            ORDER BY round_num
            """,
            [match_id, game_id],
        ).fetchall()

        notable_rows = con.execute(
            """
            SELECT n.round_num, n.player_id, p.player_name, n.player_team_idx, n.stat_type, n.opponents
            FROM notables n
            JOIN players p USING (player_id)
            WHERE n.match_id = ? AND n.game_id = ?
            ORDER BY n.round_num, n.stat_type, p.player_id
            """,
            [match_id, game_id],
        ).fetchall()

        stat_src_rows = con.execute(
            """
            SELECT block, source, COUNT(*)
            FROM stat_source
            WHERE match_id = ? AND game_id = ?
            GROUP BY 1, 2
            ORDER BY 1, 2
            """,
            [match_id, game_id],
        ).fetchall()

        payload = {
            "fixture_label": "VCT_REFERENCE_ROUND_LEVEL_NOT_SYNTHETIC",
            "source_provider": "vct_reference",
            "source_url": VCT_REFERENCE_SOURCE_URL,
            "terms_url": VCT_REFERENCE_TERMS_URL,
            "attribution_notice": VCT_REFERENCE_ATTRIBUTION,
            "match": {
                "match_id": str(meta_row[0]),
                "event": meta_row[1],
                "season": int(meta_row[2]) if meta_row[2] is not None else None,
                "series_stage": meta_row[3],
                "series_round": meta_row[4],
                "utc_timestamp": meta_row[5].isoformat() if meta_row[5] is not None else None,
                "patch": meta_row[6],
                "team0": {"team_id": int(meta_row[7]), "name": str(meta_row[8])},
                "team1": {"team_id": int(meta_row[9]), "name": str(meta_row[10])},
            },
            "map": {
                "game_id": str(meta_row[11]),
                "map_name": str(meta_row[12]),
                "score0": int(meta_row[13]) if meta_row[13] is not None else None,
                "score1": int(meta_row[14]) if meta_row[14] is not None else None,
                "performance_available": bool(meta_row[15]),
                "economy_available": bool(meta_row[16]),
                "stat_sources": [
                    {"block": str(r[0]), "source": str(r[1]), "row_count": int(r[2])}
                    for r in stat_src_rows
                ],
            },
            "players": [
                {
                    "player_id": int(r[0]),
                    "player_name": str(r[1]),
                    "team_idx": int(r[2]),
                    "agents": [str(a) for a in (r[3] or [])],
                    "kills_all": int(r[4]) if r[4] is not None else None,
                    "deaths_all": int(r[5]) if r[5] is not None else None,
                    "assists_all": int(r[6]) if r[6] is not None else None,
                }
                for r in players_rows
            ],
            "rounds": [
                {
                    "round_num": int(r[0]),
                    "winner_team": int(r[1]) if r[1] is not None else None,
                    "winner_side": str(r[2]) if r[2] is not None else None,
                    "outcome": str(r[3]) if r[3] is not None else None,
                    "loadout_t0": int(r[4]) if r[4] is not None else None,
                    "loadout_t1": int(r[5]) if r[5] is not None else None,
                    "bank_t0": int(r[6]) if r[6] is not None else None,
                    "bank_t1": int(r[7]) if r[7] is not None else None,
                }
                for r in rounds_rows
            ],
            "notables": [
                {
                    "round_num": int(r[0]),
                    "player_id": int(r[1]),
                    "player_name": str(r[2]),
                    "player_team_idx": int(r[3]),
                    "stat_type": str(r[4]),
                    "opponents": [
                        {"name": str(opp["name"]), "agent": opp.get("agent")}
                        for opp in (r[5] or [])
                    ],
                }
                for r in notable_rows
            ],
        }
        return payload
    finally:
        con.close()


class VctReferenceNormalizer:
    """Normalizes round-level VCT Reference extracts into honest aggregate Match schemas."""

    def normalize(self, payload: dict[str, Any], *, dataset_hash: str | None = None) -> Match:
        """Convert an extracted VCT Reference map payload without fabricating timelines."""
        if str(payload.get("fixture_label") or "") != "VCT_REFERENCE_ROUND_LEVEL_NOT_SYNTHETIC":
            raise ValueError("Payload missing required VCT Reference provenance label.")

        match_meta = payload["match"]
        map_meta = payload["map"]
        raw_match_id = str(match_meta["match_id"])
        raw_game_id = str(map_meta["game_id"])
        canon_match_id = f"match:vctref:{raw_match_id}"
        canon_map_id = f"map:vctref:{raw_game_id}"

        team0 = Team(
            team_id=f"team:vctref:{match_meta['team0']['team_id']}",
            name=str(match_meta["team0"]["name"]),
            source_identifier=str(match_meta["team0"]["team_id"]),
        )
        team1 = Team(
            team_id=f"team:vctref:{match_meta['team1']['team_id']}",
            name=str(match_meta["team1"]["name"]),
            source_identifier=str(match_meta["team1"]["team_id"]),
        )
        team_by_idx = {0: team0, 1: team1}

        players: list[Player] = []
        player_id_by_name: dict[str, str] = {}
        player_id_by_src: dict[int, str] = {}
        player_team_by_pid: dict[str, str] = {}

        for pr in payload.get("players", []):
            src_pid = int(pr["player_id"])
            t_idx = int(pr["team_idx"])
            team = team_by_idx[t_idx]
            canon_pid = f"player:vctref:{src_pid}"
            agents = pr.get("agents") or []
            p_obj = Player(
                player_id=canon_pid,
                display_name=str(pr["player_name"]),
                team_id=team.team_id,
                agent_name=str(agents[0]).capitalize() if agents else None,
                source_identifier=str(src_pid),
            )
            players.append(p_obj)
            player_id_by_name[p_obj.display_name.lower()] = canon_pid
            player_id_by_src[src_pid] = canon_pid
            player_team_by_pid[canon_pid] = team.team_id

        notables_by_round: dict[int, list[dict[str, Any]]] = {}
        for nr in payload.get("notables", []):
            notables_by_round.setdefault(int(nr["round_num"]), []).append(nr)

        perf_ok = bool(map_meta.get("performance_available"))
        econ_ok = bool(map_meta.get("economy_available"))
        stat_sources = map_meta.get("stat_sources") or []
        detail_src = next(
            (s["source"] for s in stat_sources if s.get("block") == "detail"),
            "published",
        )

        # Group players per team to verify expected roster completeness
        team_counts = {
            team0.team_id: sum(1 for p in players if p.team_id == team0.team_id),
            team1.team_id: sum(1 for p in players if p.team_id == team1.team_id),
        }

        rounds_sorted = sorted(payload.get("rounds", []), key=lambda r: int(r["round_num"]))
        running_score = {team0.team_id: 0, team1.team_id: 0}
        canonical_rounds: list[Round] = []

        for rr in rounds_sorted:
            rnum = int(rr["round_num"])
            round_id = f"round:vctref:{raw_match_id}:{raw_game_id}:R{rnum:02d}"
            issues: list[DataQualityIssue] = [
                DataQualityIssue(
                    issue_code="AGGREGATE_ROUND_LEVEL_SOURCE",
                    severity=IssueSeverity.INFO,
                    affected_round=rnum,
                    explanation=(
                        "VCT Reference provides round-level outcomes, economy totals, and explicit "
                        "notables without intra-round kill chronology or timestamps."
                    ),
                    affected_capabilities=[
                        "ordered_kills",
                        "reliable_alive_states",
                        "reliable_timestamps",
                    ],
                )
            ]

            w_idx = rr.get("winner_team")
            winner_team = team_by_idx.get(int(w_idx)) if w_idx in (0, 1) else None
            winner_tid = winner_team.team_id if winner_team is not None else None
            w_side = str(rr.get("winner_side") or "").lower()

            atk_tid: str | None = None
            def_tid: str | None = None
            if winner_tid is not None and w_side in ("attack", "defense"):
                other_tid = team1.team_id if winner_tid == team0.team_id else team0.team_id
                if w_side == "attack":
                    atk_tid, def_tid = winner_tid, other_tid
                else:
                    def_tid, atk_tid = winner_tid, other_tid

            score_before = dict(running_score)
            if winner_tid is not None:
                running_score[winner_tid] = running_score.get(winner_tid, 0) + 1
            score_after = dict(running_score)

            raw_outcome = rr.get("outcome")
            ending_reason = _OUTCOME_TO_ENDING_REASON.get(str(raw_outcome or "").lower())
            outcome_verified = winner_tid is not None and ending_reason is not None

            # Distinguish missing economy / NULL values strictly from 0 values.
            l0 = rr.get("loadout_t0")
            l1 = rr.get("loadout_t1")
            team_equipment: dict[str, TeamEquipment] = {}
            if not econ_ok or l0 is None or l1 is None:
                equip_cap = CapabilityStatus.MISSING
                issues.append(
                    DataQualityIssue(
                        issue_code="MISSING_ROUND_ECONOMY",
                        severity=IssueSeverity.WARNING,
                        affected_round=rnum,
                        explanation="Map economy_available=False or round loadout total is NULL.",
                        affected_capabilities=["starting_team_equipment_values"],
                    )
                )
                for tid, val in ((team0.team_id, l0), (team1.team_id, l1)):
                    team_equipment[tid] = TeamEquipment(
                        team_id=tid,
                        equipment_value=int(val) if val is not None else None,
                        verified_player_count=team_counts[tid] if val is not None else 0,
                        expected_player_count=5,
                        valuation_method=ValuationMethod.UNAVAILABLE,
                        missing_fields=["economy_unavailable"] if val is None else [],
                        comparison_eligible=False,
                    )
            else:
                equip_cap = CapabilityStatus.VERIFIED
                for tid, val in ((team0.team_id, int(l0)), (team1.team_id, int(l1))):
                    team_equipment[tid] = TeamEquipment(
                        team_id=tid,
                        equipment_value=val,
                        verified_player_count=team_counts[tid],
                        expected_player_count=5,
                        valuation_method=ValuationMethod.SOURCE_LOADOUT_VALUE,
                        comparison_eligible=val >= 0,
                        notes=["source_reported_round_loadout_total"],
                    )

            source_bank: dict[str, int] = {}
            if rr.get("bank_t0") is not None:
                source_bank[team0.team_id] = int(rr["bank_t0"])
            if rr.get("bank_t1") is not None:
                source_bank[team1.team_id] = int(rr["bank_t1"])

            clutch_recs: list[ExplicitClutchRecord] = []
            mk_recs: list[ExplicitMultiKillRecord] = []
            for nr in notables_by_round.get(rnum, []):
                src_pid = int(nr["player_id"])
                pid = player_id_by_src.get(src_pid, f"player:vctref:{src_pid}")
                p_team = team_by_idx[int(nr["player_team_idx"])].team_id
                stat_type = str(nr["stat_type"])
                opps = nr.get("opponents") or []
                opp_ids = [
                    player_id_by_name.get(str(o.get("name", "")).lower(), str(o.get("name", "")))
                    for o in opps
                ]
                opp_agents = [str(o["agent"]).capitalize() if o.get("agent") else None for o in opps]
                if stat_type in _CLUTCH_OPPONENTS:
                    clutch_recs.append(
                        ExplicitClutchRecord(
                            player_id=pid,
                            player_team_id=p_team,
                            opponent_count=_CLUTCH_OPPONENTS[stat_type],
                            opponent_ids=opp_ids,
                            opponent_agents=opp_agents,
                            source_stat_type=stat_type,
                            derivation_source=detail_src,
                        )
                    )
                elif stat_type in _MULTIKILL_COUNTS:
                    mk_recs.append(
                        ExplicitMultiKillRecord(
                            player_id=pid,
                            player_team_id=p_team,
                            kill_count=_MULTIKILL_COUNTS[stat_type],
                            opponent_ids=opp_ids,
                            opponent_agents=opp_agents,
                            source_stat_type=stat_type,
                            derivation_source=detail_src,
                        )
                    )

            obj_cap = CapabilityStatus.PARTIAL if ending_reason is not None else CapabilityStatus.MISSING
            caps = DataCapability(
                ordered_kills=CapabilityStatus.MISSING,
                reliable_player_identities=(
                    CapabilityStatus.VERIFIED
                    if len(players) == 10
                    else CapabilityStatus.PARTIAL
                ),
                reliable_alive_states=CapabilityStatus.MISSING,
                reliable_timestamps=CapabilityStatus.MISSING,
                starting_team_equipment_values=equip_cap,
                individual_loadouts=CapabilityStatus.MISSING,
                kill_weapons=CapabilityStatus.MISSING,
                objective_events=obj_cap,
                resurrection_handling=CapabilityStatus.MISSING,
                temporary_life_state_handling=CapabilityStatus.MISSING,
                verified_round_outcomes=(
                    CapabilityStatus.VERIFIED if outcome_verified else CapabilityStatus.MISSING
                ),
                explicit_clutch_events=(
                    CapabilityStatus.VERIFIED if perf_ok else CapabilityStatus.MISSING
                ),
            )

            canonical_rounds.append(
                Round(
                    round_id=round_id,
                    round_number=rnum,
                    map_id=canon_map_id,
                    attacking_team_id=atk_tid,
                    defending_team_id=def_tid,
                    winner_team_id=winner_tid,
                    score_before=score_before,
                    score_after=score_after,
                    start_loadouts=[],
                    team_equipment=team_equipment,
                    events=[],  # Never fabricate intra-round events for round-level records
                    ending_reason=ending_reason,
                    capabilities=caps,
                    data_quality_issues=issues,
                    snapshot_selection_method=None,
                    is_complete=outcome_verified,
                    explicit_clutch_records=clutch_recs,
                    explicit_multikill_records=mk_recs,
                    source_bank_totals=source_bank,
                    round_review_only=True,
                )
            )

        expected_s0 = map_meta.get("score0")
        expected_s1 = map_meta.get("score1")
        winner_map_tid: str | None = None
        if expected_s0 is not None and expected_s1 is not None:
            if (running_score[team0.team_id], running_score[team1.team_id]) != (int(expected_s0), int(expected_s1)):
                raise ValueError(
                    f"Round winner totals {running_score} do not match expected map score {(expected_s0, expected_s1)}."
                )
            if int(expected_s0) > int(expected_s1):
                winner_map_tid = team0.team_id
            elif int(expected_s1) > int(expected_s0):
                winner_map_tid = team1.team_id

        digest = dataset_hash or hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=True).encode("utf-8")
        ).hexdigest()

        cmap = Map(
            map_id=canon_map_id,
            map_name=str(map_meta["map_name"]),
            source_map_codename=None,
            final_score={team0.team_id: running_score[team0.team_id], team1.team_id: running_score[team1.team_id]},
            winner_team_id=winner_map_tid,
            players=players,
            rounds=canonical_rounds,
            source_identifier=raw_game_id,
        )

        provenance = SourceProvenance(
            source_provider="vct_reference",
            source_url=str(payload.get("source_url") or VCT_REFERENCE_SOURCE_URL),
            dataset_hash=digest,
            schema_version=VCT_REFERENCE_SCHEMA_VERSION,
            retrieved_at=str(match_meta.get("utc_timestamp") or ""),
            attribution_notice=str(payload.get("attribution_notice") or VCT_REFERENCE_ATTRIBUTION),
            permissions={
                "local_processing": "PERMITTED",
                "public_display": "PERMITTED_NON_COMMERCIAL_WITH_ATTRIBUTION",
                "derived_data_publication": "PERMITTED_DETERMINISTIC_WITH_ATTRIBUTION",
                "external_model_inference": "DENIED_UNRESOLVED_UPSTREAM_AI_RIGHTS",
                "prohibited_uses": "NO_BETTING_GAMBLING_FANTASY_FINANCIAL",
            },
            raw_source_files={},
            extra={
                "review_mode": "COMPLETED_ROUND_REVIEW",
                "series_stage": match_meta.get("series_stage"),
                "series_round": match_meta.get("series_round"),
                "season": match_meta.get("season"),
            },
        )

        return Match(
            match_id=canon_match_id,
            tournament_name=str(match_meta.get("event") or ""),
            match_date=str(match_meta.get("utc_timestamp") or ""),
            teams=[team0, team1],
            maps=[cmap],
            source_provider="vct_reference",
            source_url=VCT_REFERENCE_SOURCE_URL,
            dataset_hash=digest,
            schema_version=VCT_REFERENCE_SCHEMA_VERSION,
            provenance=provenance,
        )

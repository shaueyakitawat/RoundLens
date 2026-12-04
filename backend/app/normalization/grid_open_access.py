"""Isolated GRID Open Access Series State adapter (summary-only on free tier)."""

from __future__ import annotations

from typing import Any

from app.schemas.capabilities import (
    CapabilityStatus,
    DataCapability,
    DataQualityIssue,
    IssueSeverity,
    SourceProvenance,
)
from app.schemas.match import Map, Match, Team
from app.schemas.round import Round

from .base import CANONICAL_SCHEMA_VERSION, NormalizationError, stable_id, stable_short_hash


class GridOpenAccessNormalizer:
    """Normalize GRID Open Access seriesState GraphQL responses without inventing intra-round events.

    Live verification on 2026-12-04 confirmed api-op.grid.gg returns final round segment
    summaries while api.grid.gg/file-download/list/{id} returns HTTP 403 Forbidden on Open Access.
    """

    source_provider = "GRID Open Access (Series State API)"

    def normalize(
        self,
        series_state_payload: dict[str, Any],
        *,
        tournament_name: str | None = None,
        match_date: str | None = None,
        source_url: str = "https://api-op.grid.gg/live-data-feed/series-state/graphql",
    ) -> Match:
        """Transform a GRID seriesState dict into a canonical Match with explicit capability gates."""
        series = series_state_payload.get("data", {}).get("seriesState") or series_state_payload.get("seriesState")
        if not isinstance(series, dict) or not series.get("id"):
            raise NormalizationError("GRID seriesState payload missing 'id'")

        series_id = str(series["id"])
        match_id = stable_id("grid", series_id)
        raw_teams = series.get("teams") or []
        teams = [
            Team(
                team_id=stable_id("grid_team", str(t["id"])),
                name=str(t.get("name") or t["id"]),
                source_identifier=str(t["id"]),
            )
            for t in raw_teams
            if isinstance(t, dict) and "id" in t
        ]
        team_id_map = {t.source_identifier: t.team_id for t in teams}

        canonical_maps: list[Map] = []
        for g in series.get("games") or []:
            gid = str(g["id"])
            map_id = stable_id("grid_map", gid)
            map_name = str((g.get("map") or {}).get("name") or "Unknown").capitalize()
            final_score = {
                team_id_map.get(str(t["id"]), str(t["id"])): int(t["score"])
                for t in g.get("teams") or []
                if isinstance(t, dict) and "id" in t and t.get("score") is not None
            }

            rounds: list[Round] = []
            running_scores = {tid: 0 for tid in team_id_map.values()}
            for seg in sorted(g.get("segments") or [], key=lambda s: int(s.get("sequenceNumber", 0))):
                rn = int(seg.get("sequenceNumber", 0))
                if rn <= 0:
                    continue
                seg_teams = seg.get("teams") or []
                winner_src = next((str(t["id"]) for t in seg_teams if t.get("won")), None)
                winner_tid = team_id_map.get(winner_src) if winner_src else None
                atk_src = next((str(t["id"]) for t in seg_teams if str(t.get("side", "")).lower() == "attack"), None)
                def_src = next((str(t["id"]) for t in seg_teams if str(t.get("side", "")).lower() == "defense"), None)
                score_before = dict(running_scores)
                if winner_tid and winner_tid in running_scores:
                    running_scores[winner_tid] += 1
                score_after = dict(running_scores)

                rounds.append(
                    Round(
                        round_id=stable_id("grid_round", gid, rn),
                        round_number=rn,
                        map_id=map_id,
                        attacking_team_id=team_id_map.get(atk_src) if atk_src else None,
                        defending_team_id=team_id_map.get(def_src) if def_src else None,
                        winner_team_id=winner_tid,
                        score_before=score_before,
                        score_after=score_after,
                        ending_reason=None,
                        capabilities=DataCapability(
                            ordered_kills=CapabilityStatus.MISSING,
                            reliable_player_identities=CapabilityStatus.PARTIAL,
                            reliable_alive_states=CapabilityStatus.MISSING,
                            reliable_timestamps=CapabilityStatus.MISSING,
                            starting_team_equipment_values=CapabilityStatus.MISSING,
                            individual_loadouts=CapabilityStatus.MISSING,
                            kill_weapons=CapabilityStatus.MISSING,
                            objective_events=CapabilityStatus.MISSING,
                            resurrection_handling=CapabilityStatus.MISSING,
                            temporary_life_state_handling=CapabilityStatus.MISSING,
                            verified_round_outcomes=(
                                CapabilityStatus.VERIFIED if winner_tid else CapabilityStatus.MISSING
                            ),
                        ),
                        data_quality_issues=[
                            DataQualityIssue(
                                issue_code="AGGREGATE_ONLY_SOURCE",
                                severity=IssueSeverity.INFO,
                                affected_round=rn,
                                explanation="GRID Open Access seriesState provides final segment state only; historical File Download API returned 403 Forbidden.",
                                affected_capabilities=[
                                    "ordered_kills",
                                    "reliable_alive_states",
                                    "starting_team_equipment_values",
                                ],
                            )
                        ],
                        is_complete=bool(seg.get("finished")),
                    )
                )

            canonical_maps.append(
                Map(
                    map_id=map_id,
                    map_name=map_name,
                    final_score=final_score or None,
                    rounds=rounds,
                    source_identifier=gid,
                )
            )

        return Match(
            canonical_schema_version=CANONICAL_SCHEMA_VERSION,
            match_id=match_id,
            tournament_name=tournament_name,
            match_date=match_date,
            teams=teams,
            maps=canonical_maps,
            source_provider=self.source_provider,
            source_url=source_url,
            dataset_hash=stable_short_hash(repr(series), length=16),
            schema_version="grid-series-state-graphql-v1",
            provenance=SourceProvenance(
                source_provider=self.source_provider,
                source_url=source_url,
                dataset_hash=stable_short_hash(repr(series), length=16),
                schema_version="grid-series-state-graphql-v1",
                permissions={"file_download_api": "HTTP_403_FORBIDDEN_ON_OPEN_ACCESS"},
            ),
        )

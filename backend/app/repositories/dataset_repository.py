"""Server-owned trusted dataset registry loading verified canonical replay datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.ai.artifacts import import_deployable_synthetic_artifacts
from app.ai.cache import FileExplanationCache
from app.ai.permissions import (
    REAL_RESTRICTED_MATCH_IDS,
    TRUSTED_SYNTHETIC_FIXTURES,
    TRUSTED_VCT_REFERENCE_SNAPSHOTS,
    GovernanceAction,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    evaluate_permission_policy,
    verify_trusted_synthetic_fixture,
    verify_vct_reference_snapshot,
)
from app.api.errors import ApiDomainError
from app.core.config import AppSettings
from app.engine.round_analysis import analyze_match
from app.engine.round_state import reconstruct_round_state
from app.normalization.validator import cross_validate_match_states
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.normalization.vct_reference import VCT_REFERENCE_ATTRIBUTION, VctReferenceNormalizer
from app.schemas.api import ObjectiveSnapshotDto, ReplayEventDto
from app.schemas.capabilities import CapabilityStatus
from app.schemas.events import CanonicalEventType, EventCategory
from app.schemas.insights import RoundAnalysisResult
from app.schemas.match import Match
from app.schemas.round import Round
from app.schemas.state import PlayerLifeState, RoundState, SpikeObjectiveState, StateQuality, StateSnapshot


def _aggregate_capabilities(rounds: list[Round]) -> dict[str, CapabilityStatus]:
    fields = (
        "ordered_kills",
        "reliable_player_identities",
        "reliable_alive_states",
        "reliable_timestamps",
        "starting_team_equipment_values",
        "individual_loadouts",
        "kill_weapons",
        "objective_events",
        "resurrection_handling",
        "temporary_life_state_handling",
        "verified_round_outcomes",
    )
    if not rounds:
        return {k: CapabilityStatus.MISSING for k in fields}
    out: dict[str, CapabilityStatus] = {}
    for fname in fields:
        vals = [getattr(r.capabilities, fname) for r in rounds]
        if all(v == CapabilityStatus.VERIFIED for v in vals):
            out[fname] = CapabilityStatus.VERIFIED
        elif any(v in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL) for v in vals):
            out[fname] = CapabilityStatus.PARTIAL
        elif all(v == CapabilityStatus.NOT_EVALUATED for v in vals):
            out[fname] = CapabilityStatus.NOT_EVALUATED
        elif all(v == CapabilityStatus.UNRELIABLE for v in vals):
            out[fname] = CapabilityStatus.UNRELIABLE
        else:
            out[fname] = CapabilityStatus.MISSING
    return out


_COMPLETED_ROUND_ONLY_ISSUE_CODES = frozenset(
    {
        "ROUND_WINNER_MISMATCH",
        "SCORE_PROGRESSION_MISMATCH",
        "INCOMPLETE_ROUND",
        "POST_DECISION_EVENT",
        "INTERMEDIATE_SNAPSHOT_ALIVE_MISMATCH",
    }
)
_POST_PLANT_STATUSES = frozenset(
    {
        SpikeObjectiveState.PLANTED,
        SpikeObjectiveState.DEFUSING,
        SpikeObjectiveState.DEFUSED,
        SpikeObjectiveState.DETONATED,
    }
)


def _snapshot_public_state(
    snap: StateSnapshot | None,
    *,
    team_a_id: str,
    team_b_id: str,
    fallback_player_states: dict[str, PlayerLifeState] | None = None,
) -> tuple[
    dict[str, PlayerLifeState],
    dict[str, int | None],
    dict[str, int | None],
    dict[str, int],
    StateQuality,
    ObjectiveSnapshotDto,
]:
    if snap is None:
        states = dict(fallback_player_states or {})
        return (
            states,
            {team_a_id: None, team_b_id: None},
            {team_a_id: None, team_b_id: None},
            {},
            StateQuality.INCOMPLETE,
            ObjectiveSnapshotDto(status=SpikeObjectiveState.UNKNOWN, site=None, is_post_plant=False),
        )
    active = {team_a_id: snap.team_a_active_count, team_b_id: snap.team_b_active_count}
    surviving = {team_a_id: snap.team_a_surviving_count, team_b_id: snap.team_b_surviving_count}
    legacy_alive = {tid: cnt for tid, cnt in surviving.items() if cnt is not None}
    obj_ctx = ObjectiveSnapshotDto(
        status=snap.spike_status,
        site=snap.spike_site,
        is_post_plant=snap.spike_status in _POST_PLANT_STATUSES,
    )
    return (
        dict(snap.player_states),
        active,
        surviving,
        legacy_alive,
        snap.state_quality,
        obj_ctx,
    )


@dataclass(frozen=True)
class PrecomputedRoundReplay:
    """Immutable startup-precomputed competitive timeline & spoiler-safe limitation index."""

    clock_verified: bool
    event_dtos: tuple[ReplayEventDto, ...]
    initial_player_states: dict[str, PlayerLifeState]
    initial_active_counts: dict[str, int | None]
    initial_surviving_counts: dict[str, int | None]
    initial_legacy_alive_counts: dict[str, int]
    initial_state_quality: StateQuality
    initial_objective_context: ObjectiveSnapshotDto
    start_limitations: tuple[str, ...]
    event_limitations_by_pos: tuple[tuple[str, ...], ...]

    def limitations_at_cursor(self, cursor_applied: int) -> list[str]:
        out: list[str] = list(self.start_limitations)
        seen = set(out)
        for pos in range(min(cursor_applied, len(self.event_limitations_by_pos))):
            for msg in self.event_limitations_by_pos[pos]:
                if msg not in seen:
                    seen.add(msg)
                    out.append(msg)
        if not self.clock_verified:
            clock_msg = (
                "Elapsed event timestamps withheld/unavailable; sequence order reflects canonical log order."
            )
            if clock_msg not in seen:
                out.append(clock_msg)
        return out


def _build_precomputed_replay(
    *,
    rnd: Round,
    state: RoundState,
    team_a_id: str,
    team_b_id: str,
    player_names: dict[str, str],
) -> PrecomputedRoundReplay:
    clock_ok = rnd.capabilities.reliable_timestamps == CapabilityStatus.VERIFIED
    excluded = set(state.excluded_post_decision_event_ids)
    comp_events = [
        ev
        for ev in sorted(rnd.events, key=lambda e: (e.sequence_index, e.event_id))
        if ev.event_id not in excluded
        and ev.event_category == EventCategory.COMPETITIVE
        and ev.event_type != CanonicalEventType.UNKNOWN
    ]
    (
        init_pstates,
        init_active,
        init_surviving,
        init_legacy,
        init_qual,
        init_obj,
    ) = _snapshot_public_state(state.initial_snapshot, team_a_id=team_a_id, team_b_id=team_b_id)

    event_dtos: list[ReplayEventDto] = []
    pos_by_event_id: dict[str, int] = {}
    for pos, ev in enumerate(comp_events):
        pos_by_event_id[ev.event_id] = pos
        snap = state.state_at(ev.event_id)
        pstates, active, surviving, legacy_alive, squal, obj_ctx = _snapshot_public_state(
            snap,
            team_a_id=team_a_id,
            team_b_id=team_b_id,
            fallback_player_states=init_pstates,
        )
        event_dtos.append(
            ReplayEventDto(
                event_id=ev.event_id,
                sequence_index=ev.sequence_index,
                event_type=ev.event_type.value,
                elapsed_seconds=ev.elapsed_seconds if clock_ok else None,
                actor_player_id=ev.actor_player_id,
                actor_name=player_names.get(ev.actor_player_id or ""),
                target_player_id=ev.target_player_id,
                target_name=player_names.get(ev.target_player_id or ""),
                team_id=ev.actor_team_id,
                weapon_name=ev.weapon_name,
                site=ev.spike_site,
                alive_counts=legacy_alive,
                player_states=pstates,
                active_player_counts=active,
                surviving_player_counts=surviving,
                state_quality=squal,
                objective_status=obj_ctx.status.value,
                objective_context=obj_ctx,
            )
        )

    start_lims: list[str] = []
    seen_start: set[str] = set()
    per_pos_lims: list[list[str]] = [[] for _ in comp_events]
    seen_pos_lims: list[set[str]] = [set() for _ in comp_events]
    all_issues = list(rnd.data_quality_issues) + list(state.data_quality_issues)
    for issue in all_issues:
        if issue.issue_code in _COMPLETED_ROUND_ONLY_ISSUE_CODES:
            continue
        if issue.affected_event is not None:
            pos = pos_by_event_id.get(issue.affected_event)
            if pos is not None and issue.explanation not in seen_pos_lims[pos]:
                seen_pos_lims[pos].add(issue.explanation)
                per_pos_lims[pos].append(issue.explanation)
        else:
            if issue.explanation not in seen_start:
                seen_start.add(issue.explanation)
                start_lims.append(issue.explanation)

    return PrecomputedRoundReplay(
        clock_verified=clock_ok,
        event_dtos=tuple(event_dtos),
        initial_player_states=init_pstates,
        initial_active_counts=init_active,
        initial_surviving_counts=init_surviving,
        initial_legacy_alive_counts=init_legacy,
        initial_state_quality=init_qual,
        initial_objective_context=init_obj,
        start_limitations=tuple(start_lims),
        event_limitations_by_pos=tuple(tuple(x) for x in per_pos_lims),
    )


@dataclass
class RegisteredDatasetEntry:
    """In-memory server-verified replay bundle mapped strictly from trusted fixtures."""

    dataset_id: str
    display_name: str
    fixture_key: str
    source_classification: SourceProvenanceClass
    source_attribution: str
    source_label: str
    dataset_checksum: str
    match: Match
    analyses_by_round: dict[int, RoundAnalysisResult]
    rounds_by_number: dict[int, Round]
    round_states_by_number: dict[int, RoundState]
    round_replays_by_number: dict[int, PrecomputedRoundReplay]
    provenance: VerifiedDatasetProvenance
    public_display_permitted: bool
    is_synthetic: bool
    capabilities: dict[str, CapabilityStatus]
    showcase_tags: dict[int, tuple[str, str]] = field(default_factory=dict)


class DatasetRepository:
    """Startup-validated, server-controlled repository enforcing strict provenance gates."""

    def __init__(self, *, settings: AppSettings, cache: FileExplanationCache) -> None:
        self.settings = settings
        self.cache = cache
        self._entries_by_match_id: dict[str, RegisteredDatasetEntry] = {}
        self._ordered_entries: list[RegisteredDatasetEntry] = []
        self._round_review_entries_by_match_id: dict[str, RegisteredDatasetEntry] = {}
        self._round_review_ordered_entries: list[RegisteredDatasetEntry] = []
        self.ready: bool = False
        self.hydration_stats: dict[str, int] = {}

    @property
    def permitted_datasets(self) -> list[RegisteredDatasetEntry]:
        return [e for e in self._ordered_entries if e.public_display_permitted]

    @property
    def round_review_datasets(self) -> list[RegisteredDatasetEntry]:
        if not self.settings.professional_review_public_enabled:
            return []
        return [e for e in self._round_review_ordered_entries if e.public_display_permitted]

    def _build_entry_from_bundle(
        self,
        *,
        dataset_id: str,
        display_name: str,
        fixture_key: str,
        provenance: VerifiedDatasetProvenance,
        bundle: dict[str, Any],
        showcase_tags: dict[int, tuple[str, str]] | None = None,
    ) -> RegisteredDatasetEntry:
        normalizer = VctHackathonNormalizer()
        match, source_pid_maps = normalizer.normalize(
            match_id=bundle["match_id"],
            tournaments=bundle["tournaments"],
            teams=bundle["teams"],
            players=bundle["players"],
            mappings=bundle["mappings"],
            raw_games_by_platform_id=bundle["games"],
        )
        if len(match.maps) != 1:
            raise ValueError("Public replay datasets must contain exactly one map.")
        canonical_map = match.maps[0]
        team_ids = [t.team_id for t in match.teams]
        team_a_id = team_ids[0]
        team_b_id = team_ids[1] if len(team_ids) > 1 else team_ids[0]
        player_teams = {p.player_id: p.team_id for p in canonical_map.players}

        # Reconstruct each round ONCE -> validate synthetic consistency -> analyze using verified states
        states_by_round_id: dict[str, RoundState] = {}
        states_by_number: dict[int, RoundState] = {}
        rounds_by_number: dict[int, Round] = {}
        for r in canonical_map.rounds:
            rs = reconstruct_round_state(
                r,
                player_teams=player_teams,
                team_a_id=team_a_id,
                team_b_id=team_b_id,
            )
            states_by_round_id[r.round_id] = rs
            states_by_number[r.round_number] = rs
            rounds_by_number[r.round_number] = r

        raw_game_events = (bundle.get("games") or {}).get(canonical_map.source_identifier)
        if isinstance(raw_game_events, list):
            cross_validate_match_states(
                match,
                states_by_round_id,
                raw_games_by_map_id={canonical_map.map_id: raw_game_events},
                source_player_id_maps=source_pid_maps,
                is_synthetic=True,
            )

        analyses = analyze_match(match, round_states_by_round_id=states_by_round_id)
        analyses_by_round = {a.round_number: a for a in analyses}
        player_names = {p.player_id: p.display_name for p in canonical_map.players}
        replays_by_number = {
            r.round_number: _build_precomputed_replay(
                rnd=r,
                state=states_by_number[r.round_number],
                team_a_id=team_a_id,
                team_b_id=team_b_id,
                player_names=player_names,
            )
            for r in canonical_map.rounds
        }

        pub_dec = evaluate_permission_policy(provenance, action=GovernanceAction.PUBLIC_DISPLAY)
        norm_mid = match.match_id.removeprefix("match:")
        if norm_mid in REAL_RESTRICTED_MATCH_IDS:
            raise PermissionError("Restricted professional match ID rejected from public repository.")

        return RegisteredDatasetEntry(
            dataset_id=dataset_id,
            display_name=display_name,
            fixture_key=fixture_key,
            source_classification=provenance.provenance_class,
            source_attribution="RoundLens Controlled Synthetic Validation Fixture (Not Real Pro Match Data)",
            source_label="SYNTHETIC REPLAY — DEMONSTRATION DATA",
            dataset_checksum=provenance.fixture_sha256 or "",
            match=match,
            analyses_by_round=analyses_by_round,
            rounds_by_number=rounds_by_number,
            round_states_by_number=states_by_number,
            round_replays_by_number=replays_by_number,
            provenance=provenance,
            public_display_permitted=pub_dec.allowed,
            is_synthetic=True,
            capabilities=_aggregate_capabilities(canonical_map.rounds),
            showcase_tags=showcase_tags or {},
        )

    def load_registered_datasets(self) -> None:
        """Load checksum-verified permitted datasets once at startup and hydrate artifacts."""
        self._entries_by_match_id.clear()
        self._ordered_entries.clear()

        registered_rounds: dict[tuple[str, str], tuple[Round, RoundAnalysisResult, VerifiedDatasetProvenance]] = {}

        # 1. Coherent 10-round synthetic exhibition replay
        exh_prov = verify_trusted_synthetic_fixture("phase5_synthetic_exhibition_replay")
        if exh_prov.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
            exh_path = TRUSTED_SYNTHETIC_FIXTURES["phase5_synthetic_exhibition_replay"]
            exh_payload = json.loads(exh_path.read_text(encoding="utf-8"))
            exh_entry = self._build_entry_from_bundle(
                dataset_id="synthetic_exhibition_haven",
                display_name="Vanguard vs Citadel — Haven (Synthetic Exhibition)",
                fixture_key="phase5_synthetic_exhibition_replay",
                provenance=exh_prov,
                bundle=exh_payload,
                showcase_tags={
                    2: ("EXH_R02_ECO", "Economy Upset: Citadel Sheriff Stop (1-1)"),
                    3: ("EXH_R03_REV", "Advantage Reversal: 5v3 Overturned in 3.8s (2-1)"),
                    5: ("EXH_R05_CLUTCH", "Objective Clutch: Riven 1v2 Post-Plant Defuse (3-2)"),
                    7: ("EXH_R07_REVIVE", "Revival Reversal: 5v2 Recovery Post-Revive (4-3)"),
                    9: ("EXH_R09_LIMITED", "Limited Evidence: Unresolved Weapon & Timing Upset (5-4)"),
                },
            )
            self._entries_by_match_id[exh_entry.match.match_id] = exh_entry
            self._ordered_entries.append(exh_entry)
            for rnum, rnd in exh_entry.rounds_by_number.items():
                registered_rounds[(exh_entry.match.match_id, rnd.round_id)] = (
                    rnd,
                    exh_entry.analyses_by_round[rnum],
                    exh_prov,
                )

        # 2. Separate independent Phase 4A/4B showcase scenarios (exposed independently, never merged)
        sc_prov = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
        if sc_prov.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
            sc_path = TRUSTED_SYNTHETIC_FIXTURES["phase4a_synthetic_scenarios"]
            sc_payload = json.loads(sc_path.read_text(encoding="utf-8"))
            for sc in sc_payload["scenarios"]:
                sc_id = str(sc["scenario_id"])
                entry = self._build_entry_from_bundle(
                    dataset_id=f"synthetic_scenario:{sc_id}",
                    display_name=f"Independent Scenario: {sc['scenario_title']}",
                    fixture_key="phase4a_synthetic_scenarios",
                    provenance=sc_prov,
                    bundle=sc["bundle"],
                )
                rnum = next(iter(entry.rounds_by_number))
                entry.showcase_tags[rnum] = (sc_id, str(sc["scenario_title"]))
                self._entries_by_match_id[entry.match.match_id] = entry
                self._ordered_entries.append(entry)
                rnd = entry.rounds_by_number[rnum]
                registered_rounds[(entry.match.match_id, rnd.round_id)] = (
                    rnd,
                    entry.analyses_by_round[rnum],
                    sc_prov,
                )

        # 3. Hydrate deployable precomputed synthetic artifacts cleanly without GEMINI_API_KEY
        self.hydration_stats = import_deployable_synthetic_artifacts(
            artifact_dir=self.settings.deployable_artifacts_dir,
            target_cache=self.cache,
            registered_rounds=registered_rounds,
        )

        # 4. Separate non-replay VCT Reference completed-round review entries (external LLM denied)
        self._round_review_entries_by_match_id.clear()
        self._round_review_ordered_entries.clear()
        for snap_key, snap_path in TRUSTED_VCT_REFERENCE_SNAPSHOTS.items():
            vct_prov = verify_vct_reference_snapshot(snap_key, path=snap_path)
            if vct_prov.provenance_class != SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL:
                continue
            vct_payload = json.loads(snap_path.read_text(encoding="utf-8"))
            match_obj = VctReferenceNormalizer().normalize(
                vct_payload, dataset_hash=vct_prov.fixture_sha256
            )
            cmap = match_obj.maps[0]
            t_ids = [t.team_id for t in match_obj.teams]
            team_a_id = t_ids[0]
            team_b_id = t_ids[1] if len(t_ids) > 1 else t_ids[0]
            pt = {p.player_id: p.team_id for p in cmap.players}
            states_by_round_id = {}
            states_by_number = {}
            rounds_by_number = {}
            for rnd in cmap.rounds:
                rs = reconstruct_round_state(
                    rnd, player_teams=pt, team_a_id=team_a_id, team_b_id=team_b_id
                )
                states_by_round_id[rnd.round_id] = rs
                states_by_number[rnd.round_number] = rs
                rounds_by_number[rnd.round_number] = rnd
            analyses = analyze_match(match_obj, round_states_by_round_id=states_by_round_id)
            analyses_by_round = {a.round_number: a for a in analyses}
            pub_dec = evaluate_permission_policy(vct_prov, action=GovernanceAction.PUBLIC_DISPLAY)
            m_meta = vct_payload.get("match") or {}
            review_entry = RegisteredDatasetEntry(
                dataset_id=snap_key,
                display_name=(
                    f"{match_obj.teams[0].name} vs {match_obj.teams[1].name} — "
                    f"{cmap.map_name} ({m_meta.get('series_round') or match_obj.tournament_name})"
                ),
                fixture_key=snap_key,
                source_classification=vct_prov.provenance_class,
                source_attribution=VCT_REFERENCE_ATTRIBUTION,
                source_label="HISTORICAL PRO MATCH REVIEW — VCT REFERENCE (NO INTRA-ROUND REPLAY)",
                dataset_checksum=vct_prov.fixture_sha256 or "",
                match=match_obj,
                analyses_by_round=analyses_by_round,
                rounds_by_number=rounds_by_number,
                round_states_by_number=states_by_number,
                round_replays_by_number={},
                provenance=vct_prov,
                public_display_permitted=pub_dec.allowed,
                is_synthetic=False,
                capabilities=_aggregate_capabilities(cmap.rounds),
                showcase_tags={},
            )
            self._round_review_entries_by_match_id[match_obj.match_id] = review_entry
            self._round_review_ordered_entries.append(review_entry)

        self.ready = len(self.permitted_datasets) > 0

    def get_entry(self, match_id: str) -> RegisteredDatasetEntry:
        norm = match_id.removeprefix("match:")
        if norm in REAL_RESTRICTED_MATCH_IDS or "restricted" in match_id.lower():
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Requested dataset is restricted and not cleared for public API display.",
            )
        entry = self._entries_by_match_id.get(match_id) or self._entries_by_match_id.get(f"match:{norm}")
        if entry is None:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_MATCH",
                message=f"Match {match_id!r} is not registered in permitted public datasets.",
            )
        if not entry.public_display_permitted or not self.settings.professional_review_public_enabled:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Dataset lacks public-display permission or is disabled by deployment policy.",
            )
        return entry

    def get_round_context(
        self,
        match_id: str,
        map_id: str,
        round_number: int,
    ) -> tuple[RegisteredDatasetEntry, Round, RoundState, RoundAnalysisResult]:
        entry = self.get_entry(match_id)
        cmap = entry.match.maps[0]
        if cmap.map_id != map_id:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_MAP",
                message=f"Map {map_id!r} not found in match {entry.match.match_id!r}.",
            )
        rnd = entry.rounds_by_number.get(round_number)
        if rnd is None:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_ROUND",
                message=f"Round {round_number} not found in map {map_id!r}.",
            )
        return (
            entry,
            rnd,
            entry.round_states_by_number[round_number],
            entry.analyses_by_round[round_number],
        )

    def get_round_review_entry(self, match_id: str) -> RegisteredDatasetEntry:
        norm = match_id.removeprefix("match:")
        if norm in REAL_RESTRICTED_MATCH_IDS or "restricted" in match_id.lower():
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Requested dataset is restricted and not cleared for public API display.",
            )
        entry = self._round_review_entries_by_match_id.get(match_id) or self._round_review_entries_by_match_id.get(
            f"match:{norm}"
        )
        if entry is None:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_MATCH",
                message=f"Match {match_id!r} is not registered in VCT Reference round-review datasets.",
            )
        if not entry.public_display_permitted or not self.settings.professional_review_public_enabled:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Dataset lacks public-display permission or is disabled by deployment policy.",
            )
        return entry

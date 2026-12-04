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
    GovernanceAction,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    evaluate_permission_policy,
    verify_trusted_synthetic_fixture,
)
from app.api.errors import ApiDomainError
from app.core.config import AppSettings
from app.engine.round_analysis import analyze_match
from app.engine.round_state import reconstruct_round_state
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.capabilities import CapabilityStatus
from app.schemas.insights import RoundAnalysisResult
from app.schemas.match import Match
from app.schemas.round import Round
from app.schemas.state import RoundState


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
        self.ready: bool = False
        self.hydration_stats: dict[str, int] = {}

    @property
    def permitted_datasets(self) -> list[RegisteredDatasetEntry]:
        return [e for e in self._ordered_entries if e.public_display_permitted]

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
        match, _ = normalizer.normalize(
            match_id=bundle["match_id"],
            tournaments=bundle["tournaments"],
            teams=bundle["teams"],
            players=bundle["players"],
            mappings=bundle["mappings"],
            raw_games_by_platform_id=bundle["games"],
        )
        canonical_map = match.maps[0]
        team_ids = [t.team_id for t in match.teams]
        team_a_id = team_ids[0]
        team_b_id = team_ids[1] if len(team_ids) > 1 else team_ids[0]
        player_teams = {p.player_id: p.team_id for p in canonical_map.players}

        analyses = analyze_match(match)
        analyses_by_round = {a.round_number: a for a in analyses}
        rounds_by_number = {r.round_number: r for r in canonical_map.rounds}
        states_by_number = {
            r.round_number: reconstruct_round_state(
                r,
                player_teams=player_teams,
                team_a_id=team_a_id,
                team_b_id=team_b_id,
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
                    showcase_tags={
                        next(iter(sc_rounds := [r for r in [1]])): (sc_id, str(sc["scenario_title"]))
                    } if False else None,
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
        if not entry.public_display_permitted:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Dataset lacks public-display permission.",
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

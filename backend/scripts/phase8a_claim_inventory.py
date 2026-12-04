"""Explicit structured claim inventory & semantic verifier for the 11 deployable explanations."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.schemas.facts import FactType
from app.schemas.insights import EvidencePackage, RoundAnalysisResult
from app.schemas.round import Round
from app.schemas.state import RoundState


class ClaimVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"


@dataclass(frozen=True)
class AtomicClaimSpec:
    claim_id: str
    section: str  # "HEADLINE" | "EXPLANATION"
    exact_text_span: str
    claim_type: str
    subject: str
    action: str
    obj: str
    numeric_value: dict[str, Any] | None = None
    team_orientation: dict[str, str] | None = None
    player_orientation: dict[str, str] | None = None
    temporal_relationship: str | None = None
    supporting_fact_ids: tuple[str, ...] = ()
    supporting_event_ids: tuple[str, ...] = ()
    relevant_limitations: tuple[str, ...] = ()


# Complete enumerated inventory covering every headline and explanation across all
# 11 deployable synthetic AI_NARRATIVE_PLAN artifacts.
STRUCTURED_CLAIM_INVENTORY: dict[tuple[str, str], list[AtomicClaimSpec]] = {
    ("match:SYNTH_4A_CLUTCH_OBJ", "round:val:synth-4a-clutch:R07"): [
        AtomicClaimSpec(
            claim_id="CLUTCH_OBJ_R07_H1",
            section="HEADLINE",
            exact_text_span="Vanguard closed Round 7 via 1v2 defuse",
            claim_type="CLUTCH_HEADLINE",
            subject="Vanguard",
            action="CLOSED_ROUND_VIA_CLUTCH_DEFUSE",
            obj="Round 7",
            numeric_value={"round_number": 7, "clutch_survivors": 1, "clutch_opponents": 2},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=(
                "fact:round:val:synth-4a-clutch:R07:CLUTCH_PERFORMANCE:01",
                "fact:round:val:synth-4a-clutch:R07:OBJECTIVE_RESOLUTION:01",
            ),
            supporting_event_ids=(
                "ev:val:synth-4a-clutch:R07:22",
                "ev:val:synth-4a-clutch:R07:25",
                "ev:val:synth-4a-clutch:R07:26",
            ),
        ),
        AtomicClaimSpec(
            claim_id="CLUTCH_OBJ_R07_E1",
            section="EXPLANATION",
            exact_text_span="Facing a 1v2 deficit in Round 7, Vex converted the clutch with 2 eliminations for Vanguard.",
            claim_type="CLUTCH_CONVERSION",
            subject="Vex",
            action="CONVERTED_CLUTCH_WITH_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"round_number": 7, "clutch_survivors": 1, "clutch_opponents": 2, "kills": 2},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            player_orientation={"clutch_player": "Vex"},
            temporal_relationship="AFTER_1V2_START",
            supporting_fact_ids=("fact:round:val:synth-4a-clutch:R07:CLUTCH_PERFORMANCE:01",),
            supporting_event_ids=(
                "ev:val:synth-4a-clutch:R07:22",
                "ev:val:synth-4a-clutch:R07:23",
                "ev:val:synth-4a-clutch:R07:24",
            ),
        ),
        AtomicClaimSpec(
            claim_id="CLUTCH_OBJ_R07_E2",
            section="EXPLANATION",
            exact_text_span="Vanguard completed the spike defuse to seal the round.",
            claim_type="OBJECTIVE_COMPLETION",
            subject="Vanguard",
            action="COMPLETED_DEFUSE",
            obj="spike",
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=("fact:round:val:synth-4a-clutch:R07:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=(
                "ev:val:synth-4a-clutch:R07:21",
                "ev:val:synth-4a-clutch:R07:25",
                "ev:val:synth-4a-clutch:R07:26",
            ),
        ),
    ],
    ("match:SYNTH_4A_NC_DEFUSE", "round:val:synth-4a-defuse-attempt:R10"): [
        AtomicClaimSpec(
            claim_id="NC_DEFUSE_R10_H1",
            section="HEADLINE",
            exact_text_span="Citadel overturned Vanguard's 5v3 Round 10 lead",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Citadel",
            action="OVERTURNED_LEAD",
            obj="Vanguard",
            numeric_value={"round_number": 10, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-4a-defuse-attempt:R10:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-4a-defuse-attempt:R10:16",),
        ),
        AtomicClaimSpec(
            claim_id="NC_DEFUSE_R10_E1",
            section="EXPLANATION",
            exact_text_span="Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 10.",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Citadel",
            action="OVERTURNED_LEAD",
            obj="Vanguard",
            numeric_value={"round_number": 10, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-4a-defuse-attempt:R10:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-4a-defuse-attempt:R10:16",),
        ),
        AtomicClaimSpec(
            claim_id="NC_DEFUSE_R10_E2",
            section="EXPLANATION",
            exact_text_span="Citadel answered with 2 consecutive eliminations in 3.0s",
            claim_type="UNANSWERED_BURST",
            subject="Citadel",
            action="UNANSWERED_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"elimination_count": 2, "duration_seconds": 3.0},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            temporal_relationship="DURING_RECOVERY",
            supporting_fact_ids=(
                "fact:round:val:synth-4a-defuse-attempt:R10:UNANSWERED_ELIMINATION_SEQUENCE:02",
            ),
            supporting_event_ids=(
                "ev:val:synth-4a-defuse-attempt:R10:18",
                "ev:val:synth-4a-defuse-attempt:R10:19",
            ),
        ),
        AtomicClaimSpec(
            claim_id="NC_DEFUSE_R10_E3",
            section="EXPLANATION",
            exact_text_span="and detonated the spike after 1 stopped defuse attempt.",
            claim_type="DETONATION_AFTER_STOPPED_DEFUSE",
            subject="Citadel",
            action="DETONATED_AFTER_STOPPED_DEFUSE",
            obj="spike",
            numeric_value={"defuse_attempts": 1},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="DEFUSE_ATTEMPT_BEFORE_DETONATION",
            supporting_fact_ids=("fact:round:val:synth-4a-defuse-attempt:R10:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=(
                "ev:val:synth-4a-defuse-attempt:R10:17",
                "ev:val:synth-4a-defuse-attempt:R10:20",
                "ev:val:synth-4a-defuse-attempt:R10:21",
                "ev:val:synth-4a-defuse-attempt:R10:22",
            ),
        ),
    ],
    ("match:SYNTH_4A_NC_REVIVE", "round:val:synth-4a-revive:R11"): [
        AtomicClaimSpec(
            claim_id="NC_REVIVE_R11_H1",
            section="HEADLINE",
            exact_text_span="Citadel reversed Round 11 deficit after revival",
            claim_type="REVIVAL_ASSISTED_REVERSAL_HEADLINE",
            subject="Citadel",
            action="REVERSED_DEFICIT_AFTER_REVIVAL",
            obj="Round 11",
            numeric_value={"round_number": 11},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="REVIVAL_BEFORE_ROUND_WIN",
            supporting_fact_ids=(
                "fact:round:val:synth-4a-revive:R11:ADVANTAGE_PEAK:01",
                "fact:round:val:synth-4a-revive:R11:RESURRECTION_IMPACT:01",
            ),
            supporting_event_ids=(
                "ev:val:synth-4a-revive:R11:17",
                "ev:val:synth-4a-revive:R11:19",
            ),
        ),
        AtomicClaimSpec(
            claim_id="NC_REVIVE_R11_E1",
            section="EXPLANATION",
            exact_text_span="Although Vanguard built a 5v2 lead,",
            claim_type="ADVANTAGE_DEFICIT_LEAD",
            subject="Vanguard",
            action="BUILT_LEAD",
            obj="Citadel",
            numeric_value={"leader_surviving": 5, "winner_surviving": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="BEFORE_RECOVERY",
            supporting_fact_ids=("fact:round:val:synth-4a-revive:R11:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-4a-revive:R11:16", "ev:val:synth-4a-revive:R11:17"),
        ),
        AtomicClaimSpec(
            claim_id="NC_REVIVE_R11_E2",
            section="EXPLANATION",
            exact_text_span="a revival restored Riven before Citadel won Round 11.",
            claim_type="RESURRECTION_RESTORATION",
            subject="Riven",
            action="RESTORED_BEFORE_WIN",
            obj="Round 11",
            numeric_value={"round_number": 11},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            player_orientation={"revived_player": "Riven"},
            temporal_relationship="REVIVAL_BEFORE_ROUND_WIN",
            supporting_fact_ids=("fact:round:val:synth-4a-revive:R11:RESURRECTION_IMPACT:01",),
            supporting_event_ids=("ev:val:synth-4a-revive:R11:19",),
        ),
        AtomicClaimSpec(
            claim_id="NC_REVIVE_R11_E3",
            section="EXPLANATION",
            exact_text_span="Riven added 1 post-revive elimination",
            claim_type="POST_REVIVE_ELIMINATIONS",
            subject="Riven",
            action="POST_REVIVE_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"post_revive_kills": 1},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            player_orientation={"revived_player": "Riven"},
            temporal_relationship="AFTER_REVIVAL",
            supporting_fact_ids=("fact:round:val:synth-4a-revive:R11:RESURRECTION_IMPACT:01",),
            supporting_event_ids=("ev:val:synth-4a-revive:R11:19", "ev:val:synth-4a-revive:R11:20"),
        ),
        AtomicClaimSpec(
            claim_id="NC_REVIVE_R11_E4",
            section="EXPLANATION",
            exact_text_span="as Citadel answered with 5 consecutive eliminations in 16.0s.",
            claim_type="UNANSWERED_BURST",
            subject="Citadel",
            action="UNANSWERED_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"elimination_count": 5, "duration_seconds": 16.0},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            temporal_relationship="DURING_RECOVERY",
            supporting_fact_ids=(
                "fact:round:val:synth-4a-revive:R11:UNANSWERED_ELIMINATION_SEQUENCE:02",
            ),
            supporting_event_ids=(
                "ev:val:synth-4a-revive:R11:18",
                "ev:val:synth-4a-revive:R11:20",
                "ev:val:synth-4a-revive:R11:21",
                "ev:val:synth-4a-revive:R11:22",
                "ev:val:synth-4a-revive:R11:23",
            ),
        ),
    ],
    ("match:SYNTH_EXHIBITION_01", "round:val:synth-exh-haven:R05"): [
        AtomicClaimSpec(
            claim_id="EXH_R05_H1",
            section="HEADLINE",
            exact_text_span="Citadel closed Round 5 via 1v2 defuse",
            claim_type="CLUTCH_HEADLINE",
            subject="Citadel",
            action="CLOSED_ROUND_VIA_CLUTCH_DEFUSE",
            obj="Round 5",
            numeric_value={"round_number": 5, "clutch_survivors": 1, "clutch_opponents": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=(
                "fact:round:val:synth-exh-haven:R05:CLUTCH_PERFORMANCE:01",
                "fact:round:val:synth-exh-haven:R05:OBJECTIVE_RESOLUTION:01",
            ),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R05:62",
                "ev:val:synth-exh-haven:R05:65",
                "ev:val:synth-exh-haven:R05:66",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R05_E1",
            section="EXPLANATION",
            exact_text_span="Facing a 1v2 deficit in Round 5, Riven converted the clutch with 2 eliminations for Citadel.",
            claim_type="CLUTCH_CONVERSION",
            subject="Riven",
            action="CONVERTED_CLUTCH_WITH_ELIMINATIONS",
            obj="Citadel",
            numeric_value={"round_number": 5, "clutch_survivors": 1, "clutch_opponents": 2, "kills": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            player_orientation={"clutch_player": "Riven"},
            temporal_relationship="AFTER_1V2_START",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R05:CLUTCH_PERFORMANCE:01",),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R05:62",
                "ev:val:synth-exh-haven:R05:63",
                "ev:val:synth-exh-haven:R05:64",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R05_E2",
            section="EXPLANATION",
            exact_text_span="Citadel completed the spike defuse to seal the round.",
            claim_type="OBJECTIVE_COMPLETION",
            subject="Citadel",
            action="COMPLETED_DEFUSE",
            obj="spike",
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R05:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R05:61",
                "ev:val:synth-exh-haven:R05:65",
                "ev:val:synth-exh-haven:R05:66",
            ),
        ),
    ],
    ("match:SYNTH_4A_ECO_UPSET", "round:val:synth-4a-eco:R05"): [
        AtomicClaimSpec(
            claim_id="ECO_R05_H1",
            section="HEADLINE",
            exact_text_span="Citadel won Round 5 despite lower equipment buy",
            claim_type="ECONOMY_HEADLINE",
            subject="Citadel",
            action="WON_LOWER_EQUIPMENT_BUY",
            obj="Round 5",
            numeric_value={"round_number": 5},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-4a-eco:R05:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="ECO_R05_E1",
            section="EXPLANATION",
            exact_text_span="Citadel overcame a 3,200-vs-19,500 equipment deficit (0.1641x) to win Round 5.",
            claim_type="EQUIPMENT_DEFICIT",
            subject="Citadel",
            action="OVERCAME_EQUIPMENT_DEFICIT",
            obj="Vanguard",
            numeric_value={
                "round_number": 5,
                "winner_equipment_value": 3200,
                "loser_equipment_value": 19500,
                "equipment_ratio": 0.1641,
            },
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-4a-eco:R05:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="ECO_R05_E2",
            section="EXPLANATION",
            exact_text_span="Citadel recorded 3 Sheriff eliminations",
            claim_type="WEAPON_ELIMINATIONS",
            subject="Citadel",
            action="RECORDED_WEAPON_ELIMINATIONS",
            obj="Sheriff",
            numeric_value={"weapon_kill_count": 3, "weapon_name": "Sheriff"},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-4a-eco:R05:UNDER_EQUIPPED_KILL_WEAPONS:01",),
            supporting_event_ids=(
                "ev:val:synth-4a-eco:R05:15",
                "ev:val:synth-4a-eco:R05:16",
                "ev:val:synth-4a-eco:R05:19",
            ),
        ),
        AtomicClaimSpec(
            claim_id="ECO_R05_E3",
            section="EXPLANATION",
            exact_text_span="and detonated the spike;",
            claim_type="OBJECTIVE_COMPLETION",
            subject="Citadel",
            action="DETONATED_SPIKE",
            obj="spike",
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=("fact:round:val:synth-4a-eco:R05:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=("ev:val:synth-4a-eco:R05:17", "ev:val:synth-4a-eco:R05:21"),
        ),
        AtomicClaimSpec(
            claim_id="ECO_R05_E4",
            section="EXPLANATION",
            exact_text_span="enemy duel weapons unavailable.",
            claim_type="LIMITATION_DISCLOSURE",
            subject="opponent held duel weapons",
            action="DISCLOSED_UNAVAILABLE",
            obj="starting-loadout snapshots",
            supporting_fact_ids=("fact:round:val:synth-4a-eco:R05:UNDER_EQUIPPED_KILL_WEAPONS:01",),
            relevant_limitations=("opponent_held_weapon_unavailable",),
        ),
    ],
    ("match:SYNTH_4A_ADV_REV", "round:val:synth-4a-adv-rev:R03"): [
        AtomicClaimSpec(
            claim_id="ADV_REV_R03_H1",
            section="HEADLINE",
            exact_text_span="Citadel overturned Vanguard's 5v3 Round 3 lead",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Citadel",
            action="OVERTURNED_LEAD",
            obj="Vanguard",
            numeric_value={"round_number": 3, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-4a-adv-rev:R03:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-4a-adv-rev:R03:16",),
        ),
        AtomicClaimSpec(
            claim_id="ADV_REV_R03_E1",
            section="EXPLANATION",
            exact_text_span="Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 3.",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Citadel",
            action="OVERTURNED_LEAD",
            obj="Vanguard",
            numeric_value={"round_number": 3, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-4a-adv-rev:R03:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-4a-adv-rev:R03:16",),
        ),
        AtomicClaimSpec(
            claim_id="ADV_REV_R03_E2",
            section="EXPLANATION",
            exact_text_span="Citadel answered with 3 consecutive eliminations in 3.8s",
            claim_type="UNANSWERED_BURST",
            subject="Citadel",
            action="UNANSWERED_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"elimination_count": 3, "duration_seconds": 3.8},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            temporal_relationship="DURING_RECOVERY",
            supporting_fact_ids=(
                "fact:round:val:synth-4a-adv-rev:R03:UNANSWERED_ELIMINATION_SEQUENCE:02",
            ),
            supporting_event_ids=(
                "ev:val:synth-4a-adv-rev:R03:17",
                "ev:val:synth-4a-adv-rev:R03:18",
                "ev:val:synth-4a-adv-rev:R03:19",
            ),
        ),
        AtomicClaimSpec(
            claim_id="ADV_REV_R03_E3",
            section="EXPLANATION",
            exact_text_span="as Sable flipped the lead to 3v2.",
            claim_type="LEAD_FLIP",
            subject="Sable",
            action="FLIPPED_LEAD",
            obj="3v2",
            numeric_value={"winner_surviving": 3, "loser_surviving": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            player_orientation={"transferring_player": "Sable"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-4a-adv-rev:R03:ADVANTAGE_TRANSFERRED:01",),
            supporting_event_ids=("ev:val:synth-4a-adv-rev:R03:19",),
        ),
    ],
    ("match:SYNTH_4A_NC_LIMITED", "round:val:synth-4a-limited:R08"): [
        AtomicClaimSpec(
            claim_id="NC_LIM_R08_H1",
            section="HEADLINE",
            exact_text_span="Citadel won Round 8 despite lower equipment buy",
            claim_type="ECONOMY_HEADLINE",
            subject="Citadel",
            action="WON_LOWER_EQUIPMENT_BUY",
            obj="Round 8",
            numeric_value={"round_number": 8},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-4a-limited:R08:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="NC_LIM_R08_E1",
            section="EXPLANATION",
            exact_text_span="Citadel overcame a 0-vs-19,500 equipment deficit (0.0x) to win Round 8",
            claim_type="EQUIPMENT_DEFICIT",
            subject="Citadel",
            action="OVERCAME_EQUIPMENT_DEFICIT",
            obj="Vanguard",
            numeric_value={
                "round_number": 8,
                "winner_equipment_value": 0,
                "loser_equipment_value": 19500,
                "equipment_ratio": 0.0,
            },
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-4a-limited:R08:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="NC_LIM_R08_E2",
            section="EXPLANATION",
            exact_text_span="(limited telemetry).",
            claim_type="LIMITED_EVIDENCE_NOTICE",
            subject="Round 8 telemetry",
            action="DISCLOSED_LIMITED_TELEMETRY",
            obj="missing kill weapons and timestamps",
            relevant_limitations=(
                "At least one kill weapon could not be resolved from GUID.",
                "Timestamps unavailable for duration calculation.",
            ),
        ),
        AtomicClaimSpec(
            claim_id="NC_LIM_R08_E3",
            section="EXPLANATION",
            exact_text_span="Citadel detonated the spike.",
            claim_type="OBJECTIVE_COMPLETION",
            subject="Citadel",
            action="DETONATED_SPIKE",
            obj="spike",
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=("fact:round:val:synth-4a-limited:R08:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=("ev:val:synth-4a-limited:R08:17", "ev:val:synth-4a-limited:R08:18"),
        ),
    ],
    ("match:SYNTH_EXHIBITION_01", "round:val:synth-exh-haven:R07"): [
        AtomicClaimSpec(
            claim_id="EXH_R07_H1",
            section="HEADLINE",
            exact_text_span="Citadel reversed Round 7 deficit after revival",
            claim_type="REVIVAL_ASSISTED_REVERSAL_HEADLINE",
            subject="Citadel",
            action="REVERSED_DEFICIT_AFTER_REVIVAL",
            obj="Round 7",
            numeric_value={"round_number": 7},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="REVIVAL_BEFORE_ROUND_WIN",
            supporting_fact_ids=(
                "fact:round:val:synth-exh-haven:R07:ADVANTAGE_PEAK:01",
                "fact:round:val:synth-exh-haven:R07:RESURRECTION_IMPACT:01",
            ),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R07:84",
                "ev:val:synth-exh-haven:R07:86",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R07_E1",
            section="EXPLANATION",
            exact_text_span="Although Vanguard built a 5v2 lead,",
            claim_type="ADVANTAGE_DEFICIT_LEAD",
            subject="Vanguard",
            action="BUILT_LEAD",
            obj="Citadel",
            numeric_value={"leader_surviving": 5, "winner_surviving": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="BEFORE_RECOVERY",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R07:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R07:83", "ev:val:synth-exh-haven:R07:84"),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R07_E2",
            section="EXPLANATION",
            exact_text_span="a revival restored Riven before Citadel won Round 7.",
            claim_type="RESURRECTION_RESTORATION",
            subject="Riven",
            action="RESTORED_BEFORE_WIN",
            obj="Round 7",
            numeric_value={"round_number": 7},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            player_orientation={"revived_player": "Riven"},
            temporal_relationship="REVIVAL_BEFORE_ROUND_WIN",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R07:RESURRECTION_IMPACT:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R07:86",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R07_E3",
            section="EXPLANATION",
            exact_text_span="Riven added 2 post-revive eliminations",
            claim_type="POST_REVIVE_ELIMINATIONS",
            subject="Riven",
            action="POST_REVIVE_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"post_revive_kills": 2},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            player_orientation={"revived_player": "Riven"},
            temporal_relationship="AFTER_REVIVAL",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R07:RESURRECTION_IMPACT:01",),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R07:86",
                "ev:val:synth-exh-haven:R07:87",
                "ev:val:synth-exh-haven:R07:88",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R07_E4",
            section="EXPLANATION",
            exact_text_span="as Citadel answered with 5 consecutive eliminations in 14.0s.",
            claim_type="UNANSWERED_BURST",
            subject="Citadel",
            action="UNANSWERED_ELIMINATIONS",
            obj="Vanguard",
            numeric_value={"elimination_count": 5, "duration_seconds": 14.0},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            temporal_relationship="DURING_RECOVERY",
            supporting_fact_ids=(
                "fact:round:val:synth-exh-haven:R07:UNANSWERED_ELIMINATION_SEQUENCE:02",
            ),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R07:85",
                "ev:val:synth-exh-haven:R07:87",
                "ev:val:synth-exh-haven:R07:88",
                "ev:val:synth-exh-haven:R07:89",
                "ev:val:synth-exh-haven:R07:90",
            ),
        ),
    ],
    ("match:SYNTH_EXHIBITION_01", "round:val:synth-exh-haven:R02"): [
        AtomicClaimSpec(
            claim_id="EXH_R02_H1",
            section="HEADLINE",
            exact_text_span="Citadel won Round 2 despite lower equipment buy",
            claim_type="ECONOMY_HEADLINE",
            subject="Citadel",
            action="WON_LOWER_EQUIPMENT_BUY",
            obj="Round 2",
            numeric_value={"round_number": 2},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R02:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R02_E1",
            section="EXPLANATION",
            exact_text_span="Citadel overcame a 3,200-vs-14,300 equipment deficit (0.2238x) to win Round 2.",
            claim_type="EQUIPMENT_DEFICIT",
            subject="Citadel",
            action="OVERCAME_EQUIPMENT_DEFICIT",
            obj="Vanguard",
            numeric_value={
                "round_number": 2,
                "winner_equipment_value": 3200,
                "loser_equipment_value": 14300,
                "equipment_ratio": 0.2238,
            },
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R02:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R02_E2",
            section="EXPLANATION",
            exact_text_span="Citadel recorded 5 Sheriff eliminations;",
            claim_type="WEAPON_ELIMINATIONS",
            subject="Citadel",
            action="RECORDED_WEAPON_ELIMINATIONS",
            obj="Sheriff",
            numeric_value={"weapon_kill_count": 5, "weapon_name": "Sheriff"},
            team_orientation={"acting_team": "Citadel", "opposing_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R02:UNDER_EQUIPPED_KILL_WEAPONS:01",),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R02:18",
                "ev:val:synth-exh-haven:R02:19",
                "ev:val:synth-exh-haven:R02:20",
                "ev:val:synth-exh-haven:R02:21",
                "ev:val:synth-exh-haven:R02:22",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R02_E3",
            section="EXPLANATION",
            exact_text_span="enemy duel weapons unavailable.",
            claim_type="LIMITATION_DISCLOSURE",
            subject="opponent held duel weapons",
            action="DISCLOSED_UNAVAILABLE",
            obj="starting-loadout snapshots",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R02:UNDER_EQUIPPED_KILL_WEAPONS:01",),
            relevant_limitations=("opponent_held_weapon_unavailable",),
        ),
    ],
    ("match:SYNTH_EXHIBITION_01", "round:val:synth-exh-haven:R09"): [
        AtomicClaimSpec(
            claim_id="EXH_R09_H1",
            section="HEADLINE",
            exact_text_span="Citadel won Round 9 despite lower equipment buy",
            claim_type="ECONOMY_HEADLINE",
            subject="Citadel",
            action="WON_LOWER_EQUIPMENT_BUY",
            obj="Round 9",
            numeric_value={"round_number": 9},
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R09:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R09_E1",
            section="EXPLANATION",
            exact_text_span="Citadel overcame a 0-vs-19,500 equipment deficit (0.0x) to win Round 9",
            claim_type="EQUIPMENT_DEFICIT",
            subject="Citadel",
            action="OVERCAME_EQUIPMENT_DEFICIT",
            obj="Vanguard",
            numeric_value={
                "round_number": 9,
                "winner_equipment_value": 0,
                "loser_equipment_value": 19500,
                "equipment_ratio": 0.0,
            },
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R09:EQUIPMENT_DISPARITY:01",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R09_E2",
            section="EXPLANATION",
            exact_text_span="(limited telemetry).",
            claim_type="LIMITED_EVIDENCE_NOTICE",
            subject="Round 9 telemetry",
            action="DISCLOSED_LIMITED_TELEMETRY",
            obj="missing kill weapon and timestamps",
            relevant_limitations=(
                "At least one kill weapon could not be resolved from GUID.",
                "Timestamps unavailable for duration calculation.",
            ),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R09_E3",
            section="EXPLANATION",
            exact_text_span="Citadel completed the spike defuse.",
            claim_type="OBJECTIVE_COMPLETION",
            subject="Citadel",
            action="COMPLETED_DEFUSE",
            obj="spike",
            team_orientation={"winner_team": "Citadel", "loser_team": "Vanguard"},
            temporal_relationship="AT_ROUND_END",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R09:OBJECTIVE_RESOLUTION:01",),
            supporting_event_ids=(
                "ev:val:synth-exh-haven:R09:106",
                "ev:val:synth-exh-haven:R09:112",
                "ev:val:synth-exh-haven:R09:113",
            ),
        ),
    ],
    ("match:SYNTH_EXHIBITION_01", "round:val:synth-exh-haven:R03"): [
        AtomicClaimSpec(
            claim_id="EXH_R03_H1",
            section="HEADLINE",
            exact_text_span="Vanguard overturned Citadel's 5v3 Round 3 lead",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Vanguard",
            action="OVERTURNED_LEAD",
            obj="Citadel",
            numeric_value={"round_number": 3, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R03:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R03:29",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R03_E1",
            section="EXPLANATION",
            exact_text_span="Despite Citadel building a 5v3 lead, Vanguard recovered to win Round 3.",
            claim_type="ADVANTAGE_REVERSAL_OUTCOME",
            subject="Vanguard",
            action="OVERTURNED_LEAD",
            obj="Citadel",
            numeric_value={"round_number": 3, "leader_surviving": 5, "winner_surviving": 3},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            temporal_relationship="AFTER_PEAK_LEAD",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R03:ADVANTAGE_PEAK:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R03:29",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R03_E2",
            section="EXPLANATION",
            exact_text_span="Vanguard restored parity",
            claim_type="PARITY_RESTORATION",
            subject="Vanguard",
            action="RESTORED_PARITY",
            obj="3v3",
            numeric_value={"winner_surviving": 3, "loser_surviving": 3},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            temporal_relationship="BEFORE_LEAD_FLIP",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R03:PARITY_RESTORED:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R03:31",),
        ),
        AtomicClaimSpec(
            claim_id="EXH_R03_E3",
            section="EXPLANATION",
            exact_text_span="before Kiro flipped the lead to 3v2.",
            claim_type="LEAD_FLIP",
            subject="Kiro",
            action="FLIPPED_LEAD",
            obj="3v2",
            numeric_value={"winner_surviving": 3, "loser_surviving": 2},
            team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
            player_orientation={"transferring_player": "Kiro"},
            temporal_relationship="AFTER_PARITY_RESTORED",
            supporting_fact_ids=("fact:round:val:synth-exh-haven:R03:ADVANTAGE_TRANSFERRED:01",),
            supporting_event_ids=("ev:val:synth-exh-haven:R03:31", "ev:val:synth-exh-haven:R03:32"),
        ),
    ],
}


def check_text_span_coverage(
    *,
    headline: str,
    explanation: str,
    claims: list[AtomicClaimSpec],
    team_names: dict[str, str],
    player_names: dict[str, str],
) -> dict[str, Any]:
    """Verify every substantive span and token in headline + explanation is captured by claims."""
    missing_spans: list[str] = []
    headline_spans: list[str] = []
    explanation_spans: list[str] = []
    for c in claims:
        target = headline if c.section == "HEADLINE" else explanation
        if c.exact_text_span not in target:
            missing_spans.append(c.claim_id)
        if c.section == "HEADLINE":
            headline_spans.append(c.exact_text_span)
        else:
            explanation_spans.append(c.exact_text_span)

    combined_text = f"{headline} {explanation}"
    captured_text = " ".join(headline_spans + explanation_spans)
    uncaptured_tokens: list[str] = []

    for token_pat in (
        r"\b\d+v\d+\b",
        r"\b\d[\d,]*(?:\.\d+)?x?\b",
        r"\b(?:Sheriff|Vandal|Phantom|Classic|Spectre|Marshal)\b",
        r"\b(?:defuse|defused|detonate|detonated|revive|revival|unavailable|limited)\b",
    ):
        for m in re.finditer(token_pat, combined_text, flags=re.IGNORECASE):
            tok = m.group(0)
            if tok not in captured_text:
                uncaptured_tokens.append(tok)
    for name in list(team_names.values()) + list(player_names.values()):
        if name in combined_text and name not in captured_text:
            uncaptured_tokens.append(name)

    return {
        "all_spans_matched": len(missing_spans) == 0,
        "missing_spans": missing_spans,
        "uncaptured_tokens": sorted(set(uncaptured_tokens)),
    }


def _team_id_for_name(name: str, team_names: dict[str, str]) -> str | None:
    return next((tid for tid, tname in team_names.items() if tname == name), None)


def _player_id_for_name(name: str, player_names: dict[str, str]) -> str | None:
    return next((pid for pid, pname in player_names.items() if pname == name), None)


def verify_atomic_claim(
    claim: AtomicClaimSpec,
    *,
    canonical_round: Round,
    round_state: RoundState,
    analysis: RoundAnalysisResult,
    cited_fact_ids: list[str],
    team_names: dict[str, str],
    player_names: dict[str, str],
) -> dict[str, Any]:
    """Verify one structured atomic claim against canonical data, state, and cited facts."""
    selected_facts = (
        analysis.selected_evidence.selected_facts if analysis.selected_evidence else []
    )
    selected_by_id = {f.fact_id: f for f in selected_facts}
    events_by_id = {ev.event_id: ev for ev in canonical_round.events}
    cited_set = set(cited_fact_ids)

    checks: list[str] = []
    contradictions: list[str] = []
    missing_verification: list[str] = []

    # Check supporting_fact_ids structural presence + citation inclusion
    missing_from_selected = [
        fid for fid in claim.supporting_fact_ids if fid not in selected_by_id
    ]
    if missing_from_selected:
        missing_verification.append(f"fact_ids_missing_from_selected:{missing_from_selected}")
    missing_from_response_citations = [
        fid for fid in claim.supporting_fact_ids if fid not in cited_set
    ]

    # Check supporting_event_ids exist in canonical_round.events
    missing_events = [eid for eid in claim.supporting_event_ids if eid not in events_by_id]
    if missing_events:
        missing_verification.append(f"event_ids_missing:{missing_events}")

    nv = claim.numeric_value or {}
    to = claim.team_orientation or {}
    po = claim.player_orientation or {}

    if "round_number" in nv:
        if canonical_round.round_number != nv["round_number"]:
            contradictions.append(
                f"round_number_mismatch:{nv['round_number']}!={canonical_round.round_number}"
            )
        else:
            checks.append(f"round_number={canonical_round.round_number}")

    if "winner_team" in to:
        wt_id = _team_id_for_name(to["winner_team"], team_names)
        if wt_id is None:
            missing_verification.append(f"unknown_winner_team:{to['winner_team']}")
        elif canonical_round.winner_team_id != wt_id:
            contradictions.append(
                f"wrong_winner:claimed={wt_id},actual={canonical_round.winner_team_id}"
            )
        else:
            checks.append(f"winner={wt_id}")

    if "loser_team" in to:
        lt_id = _team_id_for_name(to["loser_team"], team_names)
        if lt_id is None:
            missing_verification.append(f"unknown_loser_team:{to['loser_team']}")
        elif canonical_round.winner_team_id == lt_id:
            contradictions.append(f"loser_actually_won:{lt_id}")
        else:
            checks.append(f"loser={lt_id}")

    ctype = claim.claim_type

    if ctype in ("ADVANTAGE_DEFICIT_LEAD", "ADVANTAGE_REVERSAL_OUTCOME"):
        peak_facts = [
            f
            for f in selected_facts
            if f.fact_type == FactType.ADVANTAGE_PEAK
            and (not claim.supporting_fact_ids or f.fact_id in claim.supporting_fact_ids)
        ]
        if not peak_facts:
            missing_verification.append("no_ADVANTAGE_PEAK_fact")
        else:
            p = peak_facts[0].payload
            wt_id = _team_id_for_name(to.get("winner_team", ""), team_names)
            lt_id = _team_id_for_name(to.get("loser_team", ""), team_names)
            if p.winning_team_id != wt_id or p.losing_team_id != lt_id:
                contradictions.append(
                    f"peak_team_orientation_mismatch:claimed=({lt_id}>{wt_id}),actual=({p.losing_team_id}>{p.winning_team_id})"
                )
            elif (p.loser_surviving, p.winner_surviving) != (
                nv.get("leader_surviving"),
                nv.get("winner_surviving"),
            ):
                contradictions.append(
                    f"peak_count_orientation_mismatch:claimed=({nv.get('leader_surviving')}v{nv.get('winner_surviving')}),actual=({p.loser_surviving}v{p.winner_surviving})"
                )
            else:
                checks.append(f"peak={p.loser_surviving}v{p.winner_surviving}_for_{lt_id}")

    elif ctype == "PARITY_RESTORATION":
        pfacts = [
            f
            for f in selected_facts
            if f.fact_type == FactType.PARITY_RESTORED
            and (not claim.supporting_fact_ids or f.fact_id in claim.supporting_fact_ids)
        ]
        if not pfacts:
            missing_verification.append("no_PARITY_RESTORED_fact")
        else:
            p = pfacts[0].payload
            wt_id = _team_id_for_name(to.get("winner_team", ""), team_names)
            lt_id = _team_id_for_name(to.get("loser_team", ""), team_names)
            w_val = p.alive_at_parity.get(wt_id or "")
            l_val = p.alive_at_parity.get(lt_id or "")
            if (w_val, l_val) != (nv.get("winner_surviving"), nv.get("loser_surviving")):
                contradictions.append(f"parity_count_mismatch:actual=({w_val},{l_val})")
            else:
                checks.append(f"parity={w_val}v{l_val}")

    elif ctype == "LEAD_FLIP":
        tfacts = [
            f
            for f in selected_facts
            if f.fact_type == FactType.ADVANTAGE_TRANSFERRED
            and (not claim.supporting_fact_ids or f.fact_id in claim.supporting_fact_ids)
        ]
        if not tfacts:
            missing_verification.append("no_ADVANTAGE_TRANSFERRED_fact")
        else:
            p = tfacts[0].payload
            wt_id = _team_id_for_name(to.get("winner_team", ""), team_names)
            lt_id = _team_id_for_name(to.get("loser_team", ""), team_names)
            pid = _player_id_for_name(po.get("transferring_player", ""), player_names)
            if p.winning_team_id != wt_id or p.losing_team_id != lt_id:
                contradictions.append("transfer_team_orientation_mismatch")
            elif pid is None or p.transferring_player_id != pid:
                contradictions.append(
                    f"wrong_transfer_player:claimed={pid},actual={p.transferring_player_id}"
                )
            elif (
                p.alive_after_transfer.get(wt_id or ""),
                p.alive_after_transfer.get(lt_id or ""),
            ) != (nv.get("winner_surviving"), nv.get("loser_surviving")):
                contradictions.append(
                    f"transfer_ratio_orientation_mismatch:claimed={nv.get('winner_surviving')}v{nv.get('loser_surviving')},actual={p.alive_after_transfer}"
                )
            else:
                if claim.temporal_relationship == "AFTER_PARITY_RESTORED":
                    par_evs = [
                        events_by_id[eid]
                        for eid in claim.supporting_event_ids
                        if eid in events_by_id
                    ]
                    if len(par_evs) >= 2 and not (
                        par_evs[0].sequence_index < par_evs[1].sequence_index
                    ):
                        contradictions.append("temporal_parity_not_before_flip")
                    else:
                        checks.append("temporal_parity_before_flip")
                checks.append(f"transfer={pid}:{nv.get('winner_surviving')}v{nv.get('loser_surviving')}")

    elif ctype == "UNANSWERED_BURST":
        bfacts = [
            f
            for f in selected_facts
            if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
            and (not claim.supporting_fact_ids or f.fact_id in claim.supporting_fact_ids)
        ]
        if not bfacts:
            missing_verification.append("no_UNANSWERED_ELIMINATION_SEQUENCE_fact")
        else:
            p = bfacts[0].payload
            act_tid = _team_id_for_name(to.get("acting_team", ""), team_names)
            if p.team_id != act_tid:
                contradictions.append(f"wrong_burst_team:claimed={act_tid},actual={p.team_id}")
            elif p.elimination_count != nv.get("elimination_count"):
                contradictions.append(
                    f"wrong_burst_count:claimed={nv.get('elimination_count')},actual={p.elimination_count}"
                )
            elif p.duration_seconds is None or round(p.duration_seconds, 1) != round(
                float(nv.get("duration_seconds", -1)), 1
            ):
                contradictions.append(
                    f"wrong_burst_duration:claimed={nv.get('duration_seconds')},actual={p.duration_seconds}"
                )
            else:
                burst_evs = [events_by_id[eid] for eid in bfacts[0].supporting_event_ids if eid in events_by_id]
                if len(burst_evs) != p.elimination_count:
                    contradictions.append("burst_event_count_mismatch")
                else:
                    checks.append(f"burst={p.elimination_count}kills_in_{p.duration_seconds}s")

    elif ctype in ("CLUTCH_CONVERSION", "CLUTCH_HEADLINE"):
        cfacts = [f for f in selected_facts if f.fact_type == FactType.CLUTCH_PERFORMANCE]
        if not cfacts:
            missing_verification.append("no_CLUTCH_PERFORMANCE_fact")
        else:
            p = cfacts[0].payload
            if p.opponent_count != nv.get("clutch_opponents"):
                contradictions.append(
                    f"wrong_clutch_opponents:claimed={nv.get('clutch_opponents')},actual={p.opponent_count}"
                )
            if "clutch_player" in po:
                cpid = _player_id_for_name(po["clutch_player"], player_names)
                if cpid is None or p.clutch_player_id != cpid:
                    contradictions.append(
                        f"wrong_clutch_player:claimed={cpid},actual={p.clutch_player_id}"
                    )
                else:
                    checks.append(f"clutch_player={cpid}")
            if "kills" in nv:
                if p.subsequent_clutch_player_kills != nv["kills"]:
                    contradictions.append(
                        f"wrong_clutch_kills:claimed={nv['kills']},actual={p.subsequent_clutch_player_kills}"
                    )
                else:
                    checks.append(f"clutch_kills={nv['kills']}")
        if ctype == "CLUTCH_HEADLINE":
            ofacts = [f for f in selected_facts if f.fact_type == FactType.OBJECTIVE_RESOLUTION]
            if not ofacts or ofacts[0].payload.objective_status != "DEFUSED" or canonical_round.ending_reason != "DEFUSE":
                contradictions.append(f"headline_defuse_contradicted:ending={canonical_round.ending_reason}")
            else:
                checks.append("ending=DEFUSE")

    elif ctype == "OBJECTIVE_COMPLETION":
        ofacts = [f for f in selected_facts if f.fact_type == FactType.OBJECTIVE_RESOLUTION]
        if not ofacts:
            missing_verification.append("no_OBJECTIVE_RESOLUTION_fact")
        else:
            op = ofacts[0].payload
            expected_status = "DEFUSED" if claim.action == "COMPLETED_DEFUSE" else "DETONATED"
            expected_end = "DEFUSE" if claim.action == "COMPLETED_DEFUSE" else "DETONATE"
            if op.objective_status != expected_status or canonical_round.ending_reason != expected_end:
                contradictions.append(
                    f"wrong_objective_completion:claimed={expected_end},actual_status={op.objective_status},ending={canonical_round.ending_reason}"
                )
            else:
                checks.append(f"objective={expected_status},ending={expected_end}")

    elif ctype == "DETONATION_AFTER_STOPPED_DEFUSE":
        ofacts = [f for f in selected_facts if f.fact_type == FactType.OBJECTIVE_RESOLUTION]
        if not ofacts:
            missing_verification.append("no_OBJECTIVE_RESOLUTION_fact")
        else:
            op = ofacts[0].payload
            if op.objective_status != "DETONATED" or canonical_round.ending_reason != "DETONATE":
                contradictions.append(f"not_detonated:actual={op.objective_status}")
            elif op.defuse_attempts != nv.get("defuse_attempts") or op.defuse_interruptions < nv.get("defuse_attempts", 0):
                contradictions.append(
                    f"stopped_defuse_mismatch:attempts={op.defuse_attempts},interruptions={op.defuse_interruptions}"
                )
            else:
                # Verify chronological sequence: defuse attempt before detonation
                evs = [events_by_id[eid] for eid in claim.supporting_event_ids if eid in events_by_id]
                def_seqs = [e.sequence_index for e in evs if "DEFUSE" in e.event_type.value]
                det_seqs = [
                    e.sequence_index
                    for e in evs
                    if e.event_type.value in ("SPIKE_DETONATED", "ROUND_DECIDED")
                ]
                if def_seqs and det_seqs and max(def_seqs) < min(det_seqs):
                    checks.append("defuse_attempt_preceded_detonation")
                else:
                    contradictions.append("temporal_defuse_not_before_detonation")

    elif ctype in ("EQUIPMENT_DEFICIT", "ECONOMY_HEADLINE"):
        efacts = [f for f in selected_facts if f.fact_type == FactType.EQUIPMENT_DISPARITY]
        if not efacts:
            missing_verification.append("no_EQUIPMENT_DISPARITY_fact")
        else:
            ep = efacts[0].payload
            wt_id = _team_id_for_name(to.get("winner_team", ""), team_names)
            lt_id = _team_id_for_name(to.get("loser_team", ""), team_names)
            if ep.winning_team_id != wt_id or ep.losing_team_id != lt_id:
                contradictions.append("economy_team_orientation_mismatch")
            elif ctype == "EQUIPMENT_DEFICIT":
                cw = nv.get("winner_equipment_value")
                cl = nv.get("loser_equipment_value")
                cr = nv.get("equipment_ratio")
                if ep.winner_equipment_value != cw or ep.loser_equipment_value != cl:
                    contradictions.append(
                        f"equipment_value_mismatch:claimed=({cw},{cl}),actual=({ep.winner_equipment_value},{ep.loser_equipment_value})"
                    )
                elif round(ep.equipment_ratio, 4) != round(float(cr), 4) or (
                    ep.loser_equipment_value > 0
                    and round(ep.winner_equipment_value / ep.loser_equipment_value, 4)
                    != round(float(cr), 4)
                ):
                    contradictions.append(
                        f"equipment_ratio_mismatch:claimed={cr},actual={ep.equipment_ratio}"
                    )
                else:
                    checks.append(f"eq={cw}v{cl}({cr}x)")
            else:
                if ep.winner_equipment_value >= ep.loser_equipment_value:
                    contradictions.append("winner_not_lower_buy")
                else:
                    checks.append("lower_equipment_buy_verified")

    elif ctype == "WEAPON_ELIMINATIONS":
        wfacts = [f for f in selected_facts if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS]
        if not wfacts:
            missing_verification.append("no_UNDER_EQUIPPED_KILL_WEAPONS_fact")
        else:
            wp = wfacts[0].payload
            act_tid = _team_id_for_name(to.get("acting_team", ""), team_names)
            wname = nv.get("weapon_name")
            wcount = nv.get("weapon_kill_count")
            matched_kills = [kw for kw in wp.kill_weapons if kw.weapon_name == wname]
            if wp.team_id != act_tid:
                contradictions.append(f"wrong_weapon_team:{wp.team_id}!={act_tid}")
            elif len(matched_kills) != wcount:
                contradictions.append(
                    f"wrong_weapon_kill_count:claimed={wcount},actual={len(matched_kills)}"
                )
            else:
                # Cross-check killer team ownership in canonical events
                for kw in matched_kills:
                    ev = events_by_id.get(kw.event_id)
                    if ev is None or ev.actor_team_id != act_tid:
                        contradictions.append(f"event_team_mismatch:{kw.event_id}")
                checks.append(f"weapon_kills={wcount}_{wname}_by_{act_tid}")

    elif ctype in ("RESURRECTION_RESTORATION", "REVIVAL_ASSISTED_REVERSAL_HEADLINE"):
        rfacts = [f for f in selected_facts if f.fact_type == FactType.RESURRECTION_IMPACT]
        if not rfacts:
            missing_verification.append("no_RESURRECTION_IMPACT_fact")
        else:
            rp = rfacts[0].payload
            if "revived_player" in po:
                rpid = _player_id_for_name(po["revived_player"], player_names)
                if rpid is None or rp.revived_player_id != rpid:
                    contradictions.append(
                        f"wrong_revived_player:claimed={rpid},actual={rp.revived_player_id}"
                    )
                else:
                    checks.append(f"revived={rpid}")
            # Temporal verification: PLAYER_REVIVED event precedes ROUND_DECIDED
            rev_events = [
                events_by_id[eid]
                for eid in rfacts[0].supporting_event_ids
                if eid in events_by_id and events_by_id[eid].event_type.value == "PLAYER_REVIVED"
            ]
            decided_events = [
                e for e in canonical_round.events if e.event_type.value == "ROUND_DECIDED"
            ]
            if rev_events and decided_events and rev_events[0].sequence_index < decided_events[0].sequence_index:
                checks.append("revival_preceded_round_end")
            else:
                contradictions.append("revival_temporal_order_unverified")

    elif ctype == "POST_REVIVE_ELIMINATIONS":
        rfacts = [f for f in selected_facts if f.fact_type == FactType.RESURRECTION_IMPACT]
        if not rfacts:
            missing_verification.append("no_RESURRECTION_IMPACT_fact")
        else:
            rp = rfacts[0].payload
            rpid = _player_id_for_name(po.get("revived_player", ""), player_names)
            if rpid is None or rp.revived_player_id != rpid:
                contradictions.append(
                    f"wrong_revived_player:claimed={rpid},actual={rp.revived_player_id}"
                )
            elif rp.subsequent_kills_by_revived_player != nv.get("post_revive_kills"):
                contradictions.append(
                    f"wrong_post_revive_kills:claimed={nv.get('post_revive_kills')},actual={rp.subsequent_kills_by_revived_player}"
                )
            else:
                rev_events = [
                    e for e in canonical_round.events
                    if e.event_type.value == "PLAYER_REVIVED" and e.target_player_id == rpid
                ]
                kill_events_after = [
                    e for e in canonical_round.events
                    if e.event_type.value == "KILL"
                    and e.actor_player_id == rpid
                    and rev_events
                    and e.sequence_index > rev_events[0].sequence_index
                ]
                if len(kill_events_after) != nv.get("post_revive_kills"):
                    contradictions.append("post_revive_event_count_mismatch")
                else:
                    checks.append(f"post_revive_kills={len(kill_events_after)}_for_{rpid}")

    elif ctype == "LIMITATION_DISCLOSURE":
        wfacts = [f for f in selected_facts if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS]
        if wfacts and wfacts[0].payload.opponent_held_weapon_unavailable:
            checks.append("opponent_held_weapon_unavailable=True")
        elif any("opponent held weapons" in l.lower() for l in analysis.limitations):
            checks.append("limitation_string_present")
        else:
            contradictions.append("opponent_weapon_limitation_not_applicable")

    elif ctype == "LIMITED_EVIDENCE_NOTICE":
        if analysis.insight_quality.value == "LIMITED_EVIDENCE" and analysis.limitations:
            checks.append(f"LIMITED_EVIDENCE({len(analysis.limitations)}_limitations)")
        else:
            contradictions.append(f"not_limited_evidence:{analysis.insight_quality.value}")

    else:
        missing_verification.append(f"unknown_claim_type:{ctype}")

    if contradictions:
        verdict = ClaimVerdict.CONTRADICTED
    elif missing_verification:
        # Distinguish completely absent source backing (NOT_VERIFIABLE) vs unsupported assertion
        if len(missing_events) > 0 or missing_from_selected:
            verdict = ClaimVerdict.UNSUPPORTED
        else:
            verdict = ClaimVerdict.NOT_VERIFIABLE
    else:
        verdict = ClaimVerdict.SUPPORTED

    return {
        "claim_id": claim.claim_id,
        "section": claim.section,
        "claim_type": claim.claim_type,
        "exact_text_span": claim.exact_text_span,
        "subject": claim.subject,
        "action": claim.action,
        "object": claim.obj,
        "numeric_value": claim.numeric_value,
        "team_orientation": claim.team_orientation,
        "player_orientation": claim.player_orientation,
        "temporal_relationship": claim.temporal_relationship,
        "supporting_fact_ids": list(claim.supporting_fact_ids),
        "supporting_event_ids": list(claim.supporting_event_ids),
        "relevant_limitations": list(claim.relevant_limitations),
        "verdict": verdict.value,
        "cited_in_response_facts": len(missing_from_response_citations) == 0,
        "missing_from_response_citations": missing_from_response_citations,
        "checks_passed": checks,
        "contradictions": contradictions,
        "missing_verification": missing_verification,
    }


def evaluate_citations_separately(
    *,
    canonical_round: Round,
    analysis: RoundAnalysisResult,
    response_fact_ids: list[str],
    response_event_ids: list[str],
    claim_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute the 5 separate structural & semantic citation metrics (never combined)."""
    selected_facts = (
        analysis.selected_evidence.selected_facts if analysis.selected_evidence else []
    )
    selected_by_id = {f.fact_id: f for f in selected_facts}
    events_by_id = {ev.event_id: ev for ev in canonical_round.events}

    # Terminal roundDecided boundary sequence index (exclude post-decision & future events)
    decided_seqs = [
        ev.sequence_index
        for ev in canonical_round.events
        if ev.event_type.value == "ROUND_DECIDED"
    ]
    max_allowed_seq = max(decided_seqs) if decided_seqs else max(
        (ev.sequence_index for ev in canonical_round.events), default=0
    )

    # 1. Fact reference resolution
    fact_resolutions = [
        {"fact_id": fid, "resolved": fid in selected_by_id} for fid in response_fact_ids
    ]
    fact_resolved_count = sum(1 for item in fact_resolutions if item["resolved"])

    # 2. Event reference resolution (deduplicated response_event_ids + fact-level event IDs)
    all_event_ids: list[str] = list(dict.fromkeys(response_event_ids))
    event_resolutions = [
        {"event_id": eid, "resolved": eid in events_by_id} for eid in all_event_ids
    ]
    event_resolved_count = sum(1 for item in event_resolutions if item["resolved"])

    # 3. Correct round scope
    fact_round_tag = f"fact:{canonical_round.round_id}:"
    event_round_prefix = f"ev:{canonical_round.round_id.removeprefix('round:')}:"
    facts_in_round_scope = all(fid.startswith(fact_round_tag) for fid in response_fact_ids)
    events_in_round_scope = all(eid.startswith(event_round_prefix) for eid in all_event_ids)
    integrity: EvidencePackage | None = analysis.selected_evidence
    summary = integrity.integrity_summary if integrity else None
    single_round_verified = bool(summary and summary.verified_single_round_scope)
    correct_round_scope = facts_in_round_scope and events_in_round_scope and single_round_verified

    # 4. Absence of excluded/future event references
    post_decision_or_future_events = [
        eid
        for eid in all_event_ids
        if eid not in events_by_id
        or not eid.startswith(event_round_prefix)
        or events_by_id[eid].sequence_index > max_allowed_seq
        or events_by_id[eid].event_type.value == "ROUND_ENDED"
    ]
    no_excluded_future_events = (
        len(post_decision_or_future_events) == 0
        and bool(summary and summary.verified_no_post_decision_events)
        and bool(summary and summary.verified_no_future_round_references)
    )

    # 5. Semantic support for associated claims
    fact_backed_claims = [c for c in claim_results if c["supporting_fact_ids"]]
    semantically_supported_claims = [
        c
        for c in fact_backed_claims
        if c["verdict"] == ClaimVerdict.SUPPORTED.value and c["cited_in_response_facts"]
    ]

    return {
        "fact_reference_resolution": {
            "total": len(fact_resolutions),
            "resolved": fact_resolved_count,
            "all_resolved": len(fact_resolutions) > 0 and fact_resolved_count == len(fact_resolutions),
            "details": fact_resolutions,
        },
        "event_reference_resolution": {
            "total": len(event_resolutions),
            "resolved": event_resolved_count,
            "all_resolved": len(event_resolutions) > 0 and event_resolved_count == len(event_resolutions),
            "details": event_resolutions,
        },
        "correct_round_scope": {
            "passed": correct_round_scope,
            "facts_in_round_scope": facts_in_round_scope,
            "events_in_round_scope": events_in_round_scope,
            "integrity_verified_single_round_scope": single_round_verified,
        },
        "absence_of_excluded_future_events": {
            "passed": no_excluded_future_events,
            "excluded_or_future_event_ids": post_decision_or_future_events,
            "integrity_no_post_decision_events": bool(summary and summary.verified_no_post_decision_events),
            "integrity_no_future_round_references": bool(summary and summary.verified_no_future_round_references),
        },
        "semantic_support_for_associated_claims": {
            "total_fact_backed_claims": len(fact_backed_claims),
            "supported_and_cited_count": len(semantically_supported_claims),
            "all_semantically_supported": len(semantically_supported_claims) == len(fact_backed_claims),
        },
    }

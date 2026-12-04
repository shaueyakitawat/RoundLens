"""Adversarial unit tests for Phase 4A.1 fact-bound validation, NarrativePlan, and fallback hardening."""

from __future__ import annotations

import json
from pathlib import Path

from app.ai import (
    DeliveryLabel,
    NarrativePlan,
    NarrativeRelationshipType,
    NarrativeTemplateId,
    ProviderResponse,
    build_llm_input_contract,
    render_contextual_deterministic_summary,
    render_narrative_plan,
    run_narrative_plan,
    run_with_single_retry,
    validate_ai_output,
    verify_trusted_synthetic_fixture,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"
TRUSTED_PROV = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")


def _build_contract(scenario_id: str):
    data = json.loads(FIXTURE_PATH.read_text())
    sc = next(item for item in data["scenarios"] if item["scenario_id"] == scenario_id)
    b = sc["bundle"]
    match, _ = VctHackathonNormalizer().normalize(
        match_id=b["match_id"],
        tournaments=b["tournaments"],
        teams=b["teams"],
        players=b["players"],
        mappings=b["mappings"],
        raw_games_by_platform_id=b["games"],
    )
    rnd = match.maps[0].rounds[0]
    res = analyze_match(match)[0]
    return build_llm_input_contract(res, provenance=TRUSTED_PROV, canonical_round=rnd)


class _SequenceMockProvider:
    is_external = True
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self, responses: list[ProviderResponse]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate_structured(self, **kwargs):
        self.calls += 1
        return self._responses.pop(0)


def test_adversarial_fact_bound_grounding_rejects_all_ten_distortion_vectors() -> None:
    adv = _build_contract("SYNTH_ADV_REV")
    adv_fid_peak = next(f.fact_id for f in adv.facts if f.fact_type.value == "ADVANTAGE_PEAK")
    adv_fid_run = next(
        f.fact_id
        for f in adv.facts
        if f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE" and f.subject_team_id == "team:TEAM_CTD"
    )

    eco = _build_contract("SYNTH_ECO_UPSET")
    eco_fids = [f.fact_id for f in eco.facts]
    eco_disp = next(f.fact_id for f in eco.facts if f.fact_type.value == "EQUIPMENT_DISPARITY")
    eco_wpn = next(f.fact_id for f in eco.facts if f.fact_type.value == "UNDER_EQUIPPED_KILL_WEAPONS")
    eco_obj = next(f.fact_id for f in eco.facts if f.fact_type.value == "OBJECTIVE_RESOLUTION")

    clutch = _build_contract("SYNTH_CLUTCH_OBJ")
    clutch_fids = [f.fact_id for f in clutch.facts[:2]]

    def _check_rejects(contract, text: str, fids: list[str], claim_text: str | None = None, claim_fids: list[str] | None = None) -> list[str]:
        _, vr = validate_ai_output(
            {
                "explanation": text,
                "used_fact_ids": fids,
                "claims": [{"text": claim_text or text, "supporting_fact_ids": claim_fids or fids}],
                "abstained": False,
                "abstention_reason": None,
            },
            contract,
        )
        assert vr.valid is False, f"Expected rejection for: {text!r}"
        return vr.errors

    # 1. Swapped player kill counts (Mako had 2 kills, claiming 3 kills by Mako)
    errs1 = _check_rejects(eco, "Citadel won after Mako scored 3 kills with Sheriff.", [eco_wpn])
    assert any("Kill count" in e or "Unverified numeric" in e for e in errs1)

    # 2. Weapon assigned to the wrong player (Riven had zero Sheriff kills in Round 5!)
    errs2 = _check_rejects(eco, "Citadel won as Riven scored an elimination with Sheriff.", [eco_wpn])
    assert any("attributed to 'riven'" in e for e in errs2)

    # 3. Reversed 5v3 orientation (claiming Citadel built 5v3 instead of Vanguard)
    errs3 = _check_rejects(adv, "Citadel built a 5v3 lead and eliminated Vanguard in Round 3.", [adv_fid_peak, adv_fid_run])
    assert any("Reversed advantage orientation" in e for e in errs3)

    # 4. Equipment values assigned to the wrong team (3,200 assigned to Vanguard!)
    errs4 = _check_rejects(eco, "Citadel beat Vanguard (3,200 credits) in Round 5.", [eco_disp])
    assert any("misassigned" in e for e in errs4)

    # 5. Valid elapsed timestamp (42.0s / 331.0s) or wrong value used as sequence duration
    errs5 = _check_rejects(eco, "Citadel eliminated Vanguard in 19.0s to win Round 5.", [eco_disp])
    assert any("duration" in e or "numeric" in e for e in errs5)

    # 6. Unsupported player name ("TenZ" / "Jett")
    errs6 = _check_rejects(adv, "Citadel reversed Round 3 after eliminations by Jett.", [adv_fid_run])
    assert any("Unsupported player/entity name" in e for e in errs6)

    # 7. Valid but irrelevant fact_id cited for objective claim (citing EQUIPMENT_DISPARITY only for detonation)
    errs7 = _check_rejects(
        eco,
        "Citadel won because the spike detonated.",
        [eco_disp],
        claim_text="Citadel won because the spike detonated.",
        claim_fids=[eco_disp],
    )
    assert any("without citing objective fact" in e for e in errs7)

    # 8. Claim text disconnected from actual explanation
    errs8 = _check_rejects(
        eco,
        "Citadel defeated Vanguard with Sheriff eliminations in Round 5.",
        [eco_wpn, eco_obj],
        claim_text="Orin completed a spike detonation.",
        claim_fids=[eco_obj],
    )
    assert any("missing from explanation" in e or "disconnected" in e for e in errs8)

    # 9. Incorrect actor attribution for spike plant (claiming Mako planted when Orin planted!)
    errs9 = _check_rejects(eco, "Citadel won after Mako planted the spike in Round 5.", eco_fids[:6])
    assert any("Attributed spike plant" in e for e in errs9)

    # 10. Unsupported tactical phrasing beyond basic blacklist ("lurked" / "flanked" / "baited")
    errs10 = _check_rejects(clutch, "Vanguard won because Vex baited and flanked Citadel with Phantom.", clutch_fids)
    assert any("speculative" in e.lower() for e in errs10)


def test_narrative_plan_validation_safe_rendering_and_limited_uncertainty() -> None:
    # Ordinary resurrection scenario without override_facts -> must include RESURRECTION_IMPACT
    rev = _build_contract("SYNTH_NC_RESURRECTION")
    rev_fid = next(f.fact_id for f in rev.facts if f.fact_type.value == "RESURRECTION_IMPACT")
    peak_fid = next(f.fact_id for f in rev.facts if f.fact_type.value == "ADVANTAGE_PEAK")
    run_fid = next(
        f.fact_id
        for f in rev.facts
        if f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE" and f.subject_team_id == "team:TEAM_CTD"
    )

    # Plan omitting mandatory RESURRECTION_IMPACT must be rejected & retried
    bad_plan = NarrativePlan(
        selected_fact_ids=[peak_fid, run_fid],
        relationship_type=NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
        narrative_order=[peak_fid, run_fid],
        template_id=NarrativeTemplateId.STANDARD_REVERSAL,
        abstained=False,
    )
    good_plan = NarrativePlan(
        selected_fact_ids=[peak_fid, rev_fid, run_fid],
        relationship_type=NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL,
        narrative_order=[peak_fid, rev_fid, run_fid],
        emphasis_fact_id=rev_fid,
        template_id=NarrativeTemplateId.REVIVAL_REVERSAL,
        abstained=False,
    )
    provider = _SequenceMockProvider([
        ProviderResponse(
            raw_text=bad_plan.model_dump_json(),
            parsed_json=bad_plan.model_dump(mode="json"),
            input_tokens=200,
            output_tokens=40,
            latency_ms=40.0,
            model_id="mock-gemini",
            provider_name="gemini",
        ),
        ProviderResponse(
            raw_text=good_plan.model_dump_json(),
            parsed_json=good_plan.model_dump(mode="json"),
            input_tokens=220,
            output_tokens=45,
            latency_ms=35.0,
            model_id="mock-gemini",
            provider_name="gemini",
        ),
    ])
    outcome = run_narrative_plan(contract=rev, provider=provider)
    assert outcome.deliverable.delivery_label == DeliveryLabel.DETERMINISTIC_NARRATIVE_PLAN
    assert outcome.deliverable.headline == "Citadel reversed Round 11 post-revive"
    assert outcome.deliverable.text is not None
    assert "Riven" in outcome.deliverable.text
    assert outcome.deliverable.word_count <= 40
    assert outcome.deliverable.sentence_count <= 2
    assert outcome.metrics.retried is True
    assert outcome.metrics.rejected_response_count == 1
    assert len(outcome.diagnostics.rejected_outputs) == 1
    # Rejected text never enters deliverable!
    assert "rejected" not in (outcome.deliverable.text or "").lower()

    # Limited evidence must preserve uncertainty in deterministic fallback & NarrativePlan
    lim = _build_contract("SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON")
    det_lim = render_contextual_deterministic_summary(lim)
    assert det_lim is not None
    assert "partial" in det_lim.lower() or "unavailable" in det_lim.lower() or "limited" in det_lim.lower()
    assert len(det_lim.split()) <= 40

    # Constrained plan renders deterministic headline and text cleanly on limited round
    disp_id = next(f.fact_id for f in lim.facts if f.fact_type.value == "EQUIPMENT_DISPARITY")
    wpn_id = next(f.fact_id for f in lim.facts if f.fact_type.value == "UNDER_EQUIPPED_KILL_WEAPONS")
    lim_plan = NarrativePlan(
        selected_fact_ids=[disp_id, wpn_id],
        relationship_type=NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION,
        narrative_order=[disp_id, wpn_id],
        template_id=NarrativeTemplateId.LIMITED_QUALIFIED,
        abstained=False,
    )
    hl, body, errs = render_narrative_plan(lim_plan, lim)
    assert errs == []
    assert hl is not None and body is not None
    assert "unavailable" in body.lower() or "limited" in body.lower()


def test_retry_cap_and_separated_deliverable_diagnostics() -> None:
    eco = _build_contract("SYNTH_ECO_UPSET")
    fid = eco.facts[0].fact_id
    bad_resp = ProviderResponse(
        raw_text='{"explanation": "Citadel won with 99,999 credits."}',
        parsed_json={
            "explanation": "Citadel won with 99,999 credits.",
            "used_fact_ids": [fid],
            "claims": [{"text": "Citadel won with 99,999 credits.", "supporting_fact_ids": [fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        input_tokens=100,
        output_tokens=20,
        thoughts_tokens=10,
        total_tokens=130,
        latency_ms=55.0,
        model_id="mock-gemini",
        provider_name="gemini",
    )
    provider = _SequenceMockProvider([bad_resp, bad_resp, bad_resp])
    outcome = run_with_single_retry(contract=eco, provider=provider, max_retries=4)
    assert provider.calls == 2
    assert outcome.metrics.attempts == 2
    assert outcome.metrics.fallback_count == 1
    assert outcome.metrics.failed_attempts_latency_ms == 110.0
    assert outcome.metrics.thoughts_tokens == 20
    assert outcome.deliverable.delivery_label == DeliveryLabel.DETERMINISTIC_SUMMARY
    assert outcome.deliverable.text is not None and "99,999" not in outcome.deliverable.text
    assert len(outcome.diagnostics.rejected_outputs) == 2

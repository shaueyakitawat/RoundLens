"""Unit tests for strict Phase 4A deterministic validation, rejection, and retry caps."""

from __future__ import annotations

import json
from pathlib import Path

from app.ai import (
    DeliveryLabel,
    ExternalAiPermissionStatus,
    FactSelectionPlan,
    ProviderResponse,
    build_llm_input_contract,
    render_selected_facts_explanation,
    run_with_single_retry,
    validate_ai_output,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"


def _build_contract(scenario_id: str, *, include_all_facts: bool = False):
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
    return build_llm_input_contract(
        res,
        canonical_round=rnd,
        synthetic_label="SYNTHETIC_EXPERIMENT",
        override_facts=res.contextual_facts if include_all_facts else None,
    )


class _SequenceMockProvider:
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self, responses: list[ProviderResponse]) -> None:
        self._responses = list(responses)
        self.prompts_seen: list[str] = []

    def generate_structured(self, *, system_prompt: str, user_prompt: str, response_schema):
        self.prompts_seen.append(user_prompt)
        return self._responses.pop(0)


def test_validator_rejects_invalid_json_and_missing_schema_fields() -> None:
    contract = _build_contract("SYNTH_ADV_REV")
    out1, val1 = validate_ai_output("{not-valid-json", contract)
    assert out1 is None
    assert val1.valid is False
    assert "Invalid JSON" in val1.errors[0]

    out2, val2 = validate_ai_output({"explanation": "Only one field"}, contract)
    assert out2 is None
    assert val2.valid is False
    assert val2.deterministic_checks["schema_valid"] is False


def test_validator_enforces_fact_ids_word_and_sentence_limits() -> None:
    contract = _build_contract("SYNTH_ADV_REV")
    valid_fid = contract.facts[0].fact_id

    # Missing fact_ids
    _, res_missing = validate_ai_output(
        {
            "explanation": "Citadel overturned a 5v3 deficit to win Round 3.",
            "used_fact_ids": [],
            "claims": [],
            "abstained": False,
            "abstention_reason": None,
        },
        contract,
    )
    assert res_missing.valid is False
    assert res_missing.deterministic_checks["fact_ids_valid"] is False

    # Unknown / future round fact_id
    _, res_unknown = validate_ai_output(
        {
            "explanation": "Citadel overturned a 5v3 deficit in Round 3.",
            "used_fact_ids": ["round_99:fact:99"],
            "claims": [
                {
                    "text": "Citadel overturned a 5v3 deficit.",
                    "supporting_fact_ids": ["round_99:fact:99"],
                }
            ],
            "abstained": False,
            "abstention_reason": None,
        },
        contract,
    )
    assert res_unknown.valid is False
    assert any("Unknown or out-of-round fact_ids" in e for e in res_unknown.errors)

    # > 40 words
    long_text = " ".join(["Citadel"] * 42) + "."
    _, res_long = validate_ai_output(
        {
            "explanation": long_text,
            "used_fact_ids": [valid_fid],
            "claims": [{"text": "Citadel won.", "supporting_fact_ids": [valid_fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        contract,
    )
    assert res_long.valid is False
    assert res_long.deterministic_checks["word_limit"] is False

    # > 2 sentences
    _, res_sents = validate_ai_output(
        {
            "explanation": "Vanguard led 5v3. Citadel got three kills. Citadel won.",
            "used_fact_ids": [valid_fid],
            "claims": [{"text": "Citadel won.", "supporting_fact_ids": [valid_fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        contract,
    )
    assert res_sents.valid is False
    assert res_sents.deterministic_checks["sentence_limit"] is False


def test_validator_catches_numeric_weapon_winner_objective_resurrection_and_speculation() -> None:
    eco_contract = _build_contract("SYNTH_ECO_UPSET")
    eco_fids = [f.fact_id for f in eco_contract.facts[:2]]

    # Numeric mismatch (12,000 vs 3,200) and unverified weapon (Operator)
    _, res_num_wpn = validate_ai_output(
        {
            "explanation": "Citadel won despite 12,000 credits using an Operator.",
            "used_fact_ids": eco_fids,
            "claims": [
                {
                    "text": "Citadel won with 12,000 credits and an Operator.",
                    "supporting_fact_ids": eco_fids,
                }
            ],
            "abstained": False,
            "abstention_reason": None,
        },
        eco_contract,
    )
    assert res_num_wpn.valid is False
    assert res_num_wpn.deterministic_checks["numeric_consistency"] is False
    assert res_num_wpn.deterministic_checks["weapon_consistency"] is False

    # Wrong winner orientation
    _, res_winner = validate_ai_output(
        {
            "explanation": "Vanguard won Round 5 against Citadel.",
            "used_fact_ids": eco_fids,
            "claims": [{"text": "Vanguard won Round 5.", "supporting_fact_ids": eco_fids}],
            "abstained": False,
            "abstention_reason": None,
        },
        eco_contract,
    )
    assert res_winner.valid is False
    assert res_winner.deterministic_checks["winner_orientation"] is False

    # Speculative tactical claim
    _, res_spec = validate_ai_output(
        {
            "explanation": "Citadel faked the site and wanted to punish rotations in Round 5.",
            "used_fact_ids": eco_fids,
            "claims": [{"text": "Citadel faked the site.", "supporting_fact_ids": eco_fids}],
            "abstained": False,
            "abstention_reason": None,
        },
        eco_contract,
    )
    assert res_spec.valid is False
    assert res_spec.deterministic_checks["no_unsupported_speculation"] is False

    # Objective attempt vs completion (defuse stopped + spike exploded)
    def_contract = _build_contract("SYNTH_NC_DEFUSE_ATTEMPT")
    def_fids = [f.fact_id for f in def_contract.facts[:2]]
    _, res_obj = validate_ai_output(
        {
            "explanation": "Vanguard defused the spike to flip Round 10.",
            "used_fact_ids": def_fids,
            "claims": [{"text": "The spike was defused.", "supporting_fact_ids": def_fids}],
            "abstained": False,
            "abstention_reason": None,
        },
        def_contract,
    )
    assert res_obj.valid is False
    assert res_obj.deterministic_checks["objective_consistency"] is False

    # Completed defuse (VCT ending_reason == DEFUSE) must be accepted
    clutch_contract = _build_contract("SYNTH_CLUTCH_OBJ")
    clutch_fids = [f.fact_id for f in clutch_contract.facts[:2]]
    _, res_defuse_ok = validate_ai_output(
        {
            "explanation": "Vex eliminated two Citadel players with a Phantom and defused the spike.",
            "used_fact_ids": clutch_fids,
            "claims": [{"text": "Vex eliminated two players and defused the spike.", "supporting_fact_ids": clutch_fids}],
            "abstained": False,
            "abstention_reason": None,
        },
        clutch_contract,
    )
    assert res_defuse_ok.valid is True
    assert res_defuse_ok.deterministic_checks["objective_consistency"] is True

    # Resurrection vs solo clutch check
    rev_contract = _build_contract("SYNTH_NC_RESURRECTION", include_all_facts=True)
    rev_fid = next(f.fact_id for f in rev_contract.facts if f.fact_type == "RESURRECTION_IMPACT")
    _, res_rev = validate_ai_output(
        {
            "explanation": "Citadel took Round 11 via a solo clutch.",
            "used_fact_ids": [rev_fid],
            "claims": [{"text": "Citadel won via a solo clutch.", "supporting_fact_ids": [rev_fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        rev_contract,
    )
    assert res_rev.valid is False
    assert any("solo clutch" in e for e in res_rev.errors)


def test_validator_requires_abstention_on_outcome_only_and_accepts_valid_abstention() -> None:
    oo_contract = _build_contract("SYNTH_NC_OUTCOME_ONLY")
    oo_fid = oo_contract.facts[0].fact_id

    _, res_forced = validate_ai_output(
        {
            "explanation": "Citadel won Round 6 despite 3,200 credits.",
            "used_fact_ids": [oo_fid],
            "claims": [{"text": "Citadel won Round 6.", "supporting_fact_ids": [oo_fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        oo_contract,
    )
    assert res_forced.valid is False
    assert res_forced.deterministic_checks["abstention_respected"] is False

    out_abstain, res_abstain = validate_ai_output(
        {
            "explanation": "",
            "used_fact_ids": [],
            "claims": [],
            "abstained": True,
            "abstention_reason": "Round is classified OUTCOME_ONLY with zero combat or plant facts.",
        },
        oo_contract,
    )
    assert out_abstain is not None and out_abstain.abstained is True
    assert res_abstain.valid is True


def test_retry_cap_max_one_and_explicit_deterministic_fallback() -> None:
    contract = _build_contract("SYNTH_ECO_UPSET")
    fid = contract.facts[0].fact_id

    # Two invalid responses (exceeds word budget / bad fact) -> must stop after 1 retry (2 calls max)
    bad_resp_1 = ProviderResponse(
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
        latency_ms=50.0,
        model_id="mock-gemini",
        provider_name="gemini",
    )
    bad_resp_2 = ProviderResponse(
        raw_text='{"explanation": "Citadel faked and won."}',
        parsed_json={
            "explanation": "Citadel faked and won.",
            "used_fact_ids": [fid],
            "claims": [{"text": "Citadel faked and won.", "supporting_fact_ids": [fid]}],
            "abstained": False,
            "abstention_reason": None,
        },
        input_tokens=110,
        output_tokens=20,
        latency_ms=45.0,
        model_id="mock-gemini",
        provider_name="gemini",
    )
    # 3rd response should never be requested
    provider = _SequenceMockProvider([bad_resp_1, bad_resp_2, bad_resp_1])
    res = run_with_single_retry(
        contract=contract,
        provider=provider,
        external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
        max_retries=5,  # intentionally passed >1 to verify hard cap of 1
    )
    assert res.attempts == 2
    assert res.retried is True
    assert len(res.rejected_outputs) == 2
    assert res.delivery_label == DeliveryLabel.DETERMINISTIC_SUMMARY
    assert res.final_text is not None and "3,200" in res.final_text
    assert res.total_input_tokens == 210
    assert res.total_output_tokens == 40


def test_constrained_fact_selection_render() -> None:
    contract = _build_contract("SYNTH_CLUTCH_OBJ")
    plan = FactSelectionPlan(
        selected_fact_ids=[f.fact_id for f in contract.facts[:2]],
        headline="Vex closed a 1v2 post-plant defuse",
        relationship_type="OBJECTIVE_CLUTCH_SEQUENCE",
        abstained=False,
        abstention_reason=None,
    )
    text, errs = render_selected_facts_explanation(plan, contract)
    assert errs == []
    assert text is not None
    assert "Vex closed a 1v2 post-plant defuse" in text
    assert "Vex converted a 1v2 situation" in text

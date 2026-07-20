from __future__ import annotations

import numpy as np
import pandas as pd

from topic_miner.infectious_innovation import (
    classify_identifiability,
    complementarity_cross_validation,
    evidence_domain_audit,
    evidence_state,
    fuzzy_infrastructure_states,
    research_priority,
    sequence_support,
    transition_matrix,
)
from topic_miner.sources.jmp import read_inequality_summary, read_world_household
from topic_miner.infectious_innovation_pipeline import _endpoint_paths, _transition_strata_coverage


def test_sequence_support_is_an_empirical_distribution():
    definitions = pd.DataFrame(
        {
            "country_code": ["AAA"] * 5,
            "sequence_type": [
                "WASH_FIRST",
                "WASH_FIRST",
                "SYNCHRONOUS",
                "ENERGY_ONLY",
                "WASH_FIRST",
            ],
        }
    )
    result = sequence_support(definitions).iloc[0]
    probability_columns = [column for column in result.index if column.startswith("support_")]
    assert np.isclose(result[probability_columns].sum(), 1.0)
    assert result["support_wash_first"] == 0.6
    assert result["modal_sequence_type"] == "WASH_FIRST"


def test_identifiability_separates_coverage_ceiling_gradual_and_clear_order():
    base = {
        "wash_observed_years": 22,
        "energy_observed_years": 22,
        "wash_start": 20.0,
        "energy_start": 20.0,
        "wash_end": 45.0,
        "energy_end": 44.0,
        "modal_support": 0.85,
        "modal_sequence_type": "WASH_FIRST",
        "support_no_dual_takeoff": 0.05,
        "support_wash_only": 0.02,
        "support_energy_only": 0.03,
    }
    assert classify_identifiability(base) == "IDENTIFIABLE_WASH_FIRST"
    assert classify_identifiability({**base, "wash_observed_years": 5}) == "COVERAGE_BLOCKED"
    assert classify_identifiability({**base, "definition_coverage": 0.5}) == "MEASUREMENT_SENSITIVE"
    assert classify_identifiability({**base, "wash_start": 94, "energy_start": 92}) == "ALREADY_HIGH_CEILING"
    assert classify_identifiability(
        {**base, "wash_start": 94, "energy_start": 92, "support_already_high_both": 0.5}
    ) == "IDENTIFIABLE_WASH_FIRST"
    assert classify_identifiability(
        {
            **base,
            "modal_sequence_type": "NO_DUAL_TAKEOFF",
            "modal_support": 0.9,
            "support_no_dual_takeoff": 0.9,
            "wash_end": 38,
            "energy_end": 37,
        }
    ) == "GRADUAL_NONDISCRETE_TRANSITION"


def test_fuzzy_states_sum_to_one_and_handle_missing_values():
    panel = pd.DataFrame(
        {
            "country_code": ["AAA", "BBB", "CCC"],
            "year": [2000, 2000, 2000],
            "wash_access": [10.0, 90.0, np.nan],
            "household_energy_access": [10.0, 90.0, 50.0],
        }
    )
    result = fuzzy_infrastructure_states(panel, threshold=50.0, scale=8.0)
    probabilities = result[
        ["p_double_gap", "p_wash_leading", "p_energy_leading", "p_dual_protection"]
    ]
    assert np.isclose(probabilities.iloc[0].sum(), 1.0)
    assert result.loc[0, "modal_state"] == "DOUBLE_GAP"
    assert result.loc[1, "modal_state"] == "DUAL_PROTECTION"
    assert result.loc[2, "state_status"] == "BLOCKED_EXPOSURE_COVERAGE"


def test_transition_matrix_counts_country_year_transitions_once():
    states = pd.DataFrame(
        {
            "country_code": ["AAA", "AAA", "AAA", "BBB", "BBB"],
            "year": [2000, 2001, 2002, 2000, 2001],
            "modal_state": [
                "DOUBLE_GAP",
                "WASH_LEADING",
                "DUAL_PROTECTION",
                "DOUBLE_GAP",
                "DOUBLE_GAP",
            ],
            "state_status": ["OBSERVED"] * 5,
        }
    )
    result = transition_matrix(states)
    assert result["transition_count"].sum() == 3
    observed = result.set_index(["from_state", "to_state"])["transition_count"]
    assert observed.loc[("DOUBLE_GAP", "WASH_LEADING")] == 1
    assert observed.loc[("DOUBLE_GAP", "DOUBLE_GAP")] == 1


def test_endpoint_paths_retain_countries_with_blocked_state_coverage():
    states = pd.DataFrame(
        {
            "country_code": ["AAA", "AAA", "BBB"],
            "year": [2000, 2021, 2000],
            "modal_state": ["DOUBLE_GAP", "DUAL_PROTECTION", None],
            "state_status": ["OBSERVED", "OBSERVED", "BLOCKED_EXPOSURE_COVERAGE"],
        }
    )
    result = _endpoint_paths(states, pd.DataFrame({"country_code": ["AAA"]}))
    assert set(result["country_code"]) == {"AAA", "BBB"}
    statuses = result.set_index("country_code")["path_status"]
    assert statuses.loc["AAA"] == "OBSERVED"
    assert statuses.loc["BBB"] == "BLOCKED_ENDPOINT_STATE_COVERAGE"


def test_transition_strata_coverage_discloses_partial_metadata():
    states = pd.DataFrame(
        {
            "country_code": ["AAA", "BBB"],
            "state_status": ["OBSERVED", "OBSERVED"],
        }
    )
    metadata = pd.DataFrame(
        {"country_code": ["AAA"], "region_name": ["R1"], "income_level": ["I1"]}
    )
    result = _transition_strata_coverage(states, metadata).set_index("stratum_type")
    assert result.loc["global", "coverage_status"] == "COMPLETE"
    assert result.loc["region", "stratum_coverage"] == 0.5
    assert result.loc["region", "coverage_status"] == "PARTIAL_METADATA_COVERAGE"


def test_evidence_state_and_priority_do_not_become_policy_rankings():
    row = {
        "stable_core": True,
        "temporal_replication_status": "PERSISTENT",
        "peer_benchmark_status": "WORSE_THAN_CONTEXT_PEERS",
        "identifiability_status": "MEASUREMENT_SENSITIVE",
        "sequence_entropy": 0.9,
        "quality_validation_status": "PASS_WDI_JMP_RECONCILIATION",
        "micro_validation_status": "PASS_WASH_INEQUALITY_VALIDATION",
        "ipw_status": "PASS_OVERLAP",
        "policy_claim_status": "NO_REGISTERED_POLICY_EVENT",
        "screen_eligible": True,
    }
    assert evidence_state(row) == "ROBUST_GAP_WORSE_THAN_CONTEXT_PEERS"
    audit = evidence_domain_audit(row)
    assert "peer=WORSE_THAN_CONTEXT_PEERS" in audit["evidence_domain_summary"]
    assert "sequence" in audit["evidence_limiting_domains"]
    assert evidence_state({**row, "policy_claim_status": "BLOCKED_FIRST_STAGE"}) == (
        "ROBUST_GAP_POLICY_DIAGNOSTIC_BLOCKED"
    )
    assert evidence_state({**row, "ipw_status": "BLOCKED_OVERLAP"}) == "SELECTION_OVERLAP_LIMITED"
    missing_peer = evidence_domain_audit({**row, "peer_benchmark_status": np.nan})
    assert "peer=BLOCKED_PEER_COVERAGE" in missing_peer["evidence_domain_summary"]
    assert "peer" in missing_peer["evidence_limiting_domains"]
    priority = research_priority(row)
    assert 0 <= priority["voi_score"] <= 100
    assert priority["ranking_boundary"] == "RESEARCH_PRIORITY_NOT_COUNTRY_PERFORMANCE"


def test_jmp_world_parser_keeps_quality_components_strict(tmp_path):
    path = tmp_path / "world.xlsx"
    water = pd.DataFrame(
        {
            "iso3": ["AAA", "BBB"],
            "year": [2000, 2000],
            "wat_basal_t": [80.0, 70.0],
            "year2": [2000, 2000],
            "wat_sm_t": [60.0, 50.0],
            "wat_imp_prem_t": [75.0, 65.0],
            "wat_imp_av_t": [70.0, 60.0],
            "wat_imp_qual_t": [55.0, np.nan],
        }
    )
    sanitation = pd.DataFrame(
        {
            "iso3": ["AAA", "BBB"],
            "year": [2000, 2000],
            "san_basal_t": [65.0, 55.0],
            "year2": [2000, 2000],
            "san_sm_t": [45.0, 35.0],
            "san_sdo_sm_t": [20.0, 10.0],
            "san_fst_sm_t": [10.0, 10.0],
            "san_sew_sm_t": [15.0, 15.0],
        }
    )
    hygiene = pd.DataFrame({"iso3": ["AAA", "BBB"], "year": [2000, 2000], "hyg_bas_t": [40, 30]})
    with pd.ExcelWriter(path) as writer:
        water.to_excel(writer, sheet_name="wat", index=False)
        sanitation.to_excel(writer, sheet_name="san", index=False)
        hygiene.to_excel(writer, sheet_name="hyg", index=False)
    result = read_world_household(path).set_index("country_code")
    assert result.loc["AAA", "jmp_wash_quality_bottleneck"] == 40.0
    assert np.isnan(result.loc["BBB", "jmp_wash_quality_bottleneck"])
    assert result.loc["BBB", "jmp_quality_components_observed"] == 4


def test_jmp_inequality_parser_exposes_wealth_gap_and_linkage_blocker(tmp_path):
    path = tmp_path / "inequality.xlsx"
    summary = pd.DataFrame(
        {
            "iso3": ["AAA", "AAA"],
            "year": [2019, 2019],
            "data_source": ["AAA_2019_SURVEY"] * 2,
            "var1": ["Water ladder", "Sanitation ladder"],
            "var2": ["Basic", "Open defecation"],
            "varname": ["w_bas", "s_od"],
            "total_q1": [20.0, 60.0],
            "total_q5": [80.0, 5.0],
        }
    )
    with pd.ExcelWriter(path) as writer:
        summary.to_excel(writer, sheet_name="data_summary", index=False)
    result = read_inequality_summary(path).set_index("varname")
    assert result.loc["w_bas", "disadvantage_gap_pp"] == 60.0
    assert result.loc["s_od", "disadvantage_gap_pp"] == 55.0
    assert result["infection_linkage_status"].eq(
        "BLOCKED_CHILD_OUTCOME_MICRODATA_NOT_IN_JMP_WORKBOOK"
    ).all()


def test_complementarity_comparison_groups_folds_by_country():
    rng = np.random.default_rng(4)
    rows = []
    for index in range(80):
        wash = rng.uniform(-1.0, 2.0)
        energy = rng.uniform(-1.0, 2.0)
        for cause in (110, 390):
            rows.append(
                {
                    "country_code": f"C{index:03d}",
                    "cause_code": cause,
                    "baseline_log_mortality": rng.normal(),
                    "wash_gain": wash,
                    "energy_gain": energy,
                    "mortality_improvement": 2.5 * wash * energy + rng.normal(scale=0.15),
                }
            )
    summary, predictions = complementarity_cross_validation(
        pd.DataFrame(rows),
        outcome="mortality_improvement",
        wash_gain="wash_gain",
        energy_gain="energy_gain",
        bootstrap_replicates=100,
        ridge_alpha=1.0,
    )
    interaction = summary.set_index("model").loc["interaction"]
    assert interaction["oof_rmse"] < summary.set_index("model").loc["additive", "oof_rmse"]
    assert interaction["support_status"] == "SUPPORT_DESCRIPTIVE_COMPLEMENTARITY"
    assert len(predictions) == len(rows)

"""Run the locked v14 certainty-stability country analysis."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT))

from scripts.phase22_validate_protocol import validate_protocol  # noqa: E402
from topic_miner.advanced_methods import JOINT_STATE_ORDER  # noqa: E402
from topic_miner.certainty_stability import (  # noqa: E402
    WindowMembership,
    bootstrap_window_membership,
    deterministic_seed,
    empirical_claim_level,
    evidence_category,
    fit_window_trajectory,
    state_match_probability,
    wilson_interval,
)


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
PROTOCOL_PATH = PACKAGE / "protocol/statistical_analysis_protocol.json"
ANALYSIS = PACKAGE / "analysis"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def probability_column(state: str) -> str:
    return "prob_" + state.lower().replace("co2 ", "co2_").replace(
        "energy ", "energy_"
    ).replace(" | ", "__")


def indicator_wide(
    observations: pd.DataFrame,
    indicator: str,
    codes: list[str],
    years: np.ndarray,
) -> pd.DataFrame:
    frame = observations[
        observations["indicator_id"].eq(indicator)
        & observations["country_code"].isin(codes)
        & observations["year"].between(int(years.min()), int(years.max()))
    ]
    wide = frame.pivot(index="country_code", columns="year", values="value")
    return wide.reindex(index=codes, columns=years)


def membership_from_row(row: pd.Series, protocol: dict) -> WindowMembership:
    probabilities = {
        state: float(row[probability_column(state)]) for state in JOINT_STATE_ORDER
    }
    return WindowMembership(
        deterministic_state=str(row["deterministic_joint_state"]),
        assigned_probability=float(row["assigned_state_probability"]),
        modal_state=str(row["modal_joint_state"]),
        modal_probability=float(row["modal_state_probability"]),
        normalized_entropy=float(row["normalized_entropy"]),
        probabilities=probabilities,
        replicates=int(protocol["membership_bootstrap"]["replicates"]),
        block_length=int(protocol["membership_bootstrap"]["block_length"]),
    )


def build_window_states(
    protocol: dict,
    countries: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    trajectory = protocol["trajectory"]
    bootstrap = protocol["membership_bootstrap"]
    certainty = protocol["certainty_stability"]
    global_seed = int(protocol["global_random_seed"])
    rows: list[dict[str, object]] = []

    for window, (start, end) in protocol["windows"].items():
        years = np.arange(start, end + 1)
        for country in countries.sort_values("country_code").itertuples():
            code = str(country.country_code)
            carbon = wides["carbon"].loc[code, years].to_numpy(float)
            energy = wides["energy"].loc[code, years].to_numpy(float)
            under5 = wides["under5"].loc[code, years].to_numpy(float)
            carbon_fit, energy_fit, membership = bootstrap_window_membership(
                years,
                carbon,
                energy,
                replicates=int(bootstrap["replicates"]),
                block_length=int(bootstrap["block_length"]),
                stable_fraction=float(trajectory["stable_fraction"]),
                bic_improvement=float(trajectory["required_bic_improvement"]),
                random_state=deterministic_seed(global_seed, code, window),
            )
            child_fit = fit_window_trajectory(
                years,
                under5,
                stable_fraction=float(trajectory["stable_fraction"]),
                bic_improvement=float(trajectory["required_bic_improvement"]),
            )
            row: dict[str, object] = {
                "country_code": code,
                "country_name": country.country_name,
                "region": country.region,
                "income_group": country.income_group,
                "window": window,
                "start_year": int(start),
                "end_year": int(end),
                "n_years": int(len(years)),
                "deterministic_joint_state": membership.deterministic_state,
                "assigned_state_probability": membership.assigned_probability,
                "modal_joint_state": membership.modal_state,
                "modal_state_probability": membership.modal_probability,
                "modal_state_agreement": membership.modal_agreement,
                "normalized_entropy": membership.normalized_entropy,
                "high_certainty": bool(
                    membership.modal_agreement
                    and membership.assigned_probability
                    >= float(certainty["high_certainty_min"])
                ),
                "co2_state": carbon_fit.state,
                "co2_model": carbon_fit.model,
                "co2_breakpoint_year": carbon_fit.breakpoint_year,
                "co2_fitted_fraction_change": carbon_fit.fitted_fraction_change,
                "energy_state": energy_fit.state,
                "energy_model": energy_fit.model,
                "energy_breakpoint_year": energy_fit.breakpoint_year,
                "energy_fitted_fraction_change": energy_fit.fitted_fraction_change,
                "under5_fitted_fraction_change": child_fit.fitted_fraction_change,
                "under5_improved_in_window": child_fit.fitted_fraction_change < 0,
            }
            for state, probability in membership.probabilities.items():
                row[probability_column(state)] = probability
            rows.append(row)
    frame = pd.DataFrame(rows).sort_values(["country_code", "start_year"])
    expected = len(countries) * len(protocol["windows"])
    if len(frame) != expected:
        raise RuntimeError(f"Expected {expected} country-window rows, found {len(frame)}")
    probability_columns = [probability_column(state) for state in JOINT_STATE_ORDER]
    if not np.allclose(frame[probability_columns].sum(axis=1), 1.0):
        raise RuntimeError("Window membership probabilities do not close to one")
    return frame


def build_certainty_stability(
    protocol: dict, window_states: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    indexed = window_states.set_index(["country_code", "window"])
    rows: list[dict[str, object]] = []
    hard_counts = {
        (early, late): 0 for early in JOINT_STATE_ORDER for late in JOINT_STATE_ORDER
    }
    expected_counts = {
        (early, late): 0.0
        for early in JOINT_STATE_ORDER
        for late in JOINT_STATE_ORDER
    }
    thresholds = protocol["certainty_stability"]

    for code in sorted(window_states["country_code"].unique()):
        early_row = indexed.loc[(code, "early")]
        late_row = indexed.loc[(code, "late")]
        full_row = indexed.loc[(code, "full")]
        early = membership_from_row(early_row, protocol)
        late = membership_from_row(late_row, protocol)
        stability = state_match_probability(early.probabilities, late.probabilities)
        category = evidence_category(
            early,
            late,
            stability,
            high_certainty=float(thresholds["high_certainty_min"]),
            low_stability=float(thresholds["low_stability_max"]),
            high_stability=float(thresholds["high_stability_min"]),
        )
        hard_counts[(early.deterministic_state, late.deterministic_state)] += 1
        for early_state in JOINT_STATE_ORDER:
            for late_state in JOINT_STATE_ORDER:
                expected_counts[(early_state, late_state)] += (
                    early.probabilities[early_state] * late.probabilities[late_state]
                )
        rows.append(
            {
                "country_code": code,
                "country_name": early_row["country_name"],
                "region": early_row["region"],
                "income_group": early_row["income_group"],
                "full_window_state": full_row["deterministic_joint_state"],
                "full_window_certainty": full_row["assigned_state_probability"],
                "early_state": early.deterministic_state,
                "early_certainty": early.assigned_probability,
                "early_modal_state": early.modal_state,
                "early_modal_agreement": early.modal_agreement,
                "early_under5_fraction_change": early_row[
                    "under5_fitted_fraction_change"
                ],
                "early_under5_improved": early_row["under5_improved_in_window"],
                "late_state": late.deterministic_state,
                "late_certainty": late.assigned_probability,
                "late_modal_state": late.modal_state,
                "late_modal_agreement": late.modal_agreement,
                "late_under5_fraction_change": late_row[
                    "under5_fitted_fraction_change"
                ],
                "late_under5_improved": late_row["under5_improved_in_window"],
                "minimum_window_certainty": min(
                    early.assigned_probability, late.assigned_probability
                ),
                "hard_state_stable": early.deterministic_state
                == late.deterministic_state,
                "hard_transition": f"{early.deterministic_state} -> {late.deterministic_state}",
                "temporal_stability_probability": stability,
                "evidence_category": category,
                "high_certainty_both_windows": bool(
                    early.assigned_probability >= float(thresholds["high_certainty_min"])
                    and late.assigned_probability >= float(thresholds["high_certainty_min"])
                    and early.modal_agreement
                    and late.modal_agreement
                ),
            }
        )

    country = pd.DataFrame(rows).sort_values("country_code")
    n = len(country)
    hard = pd.DataFrame(
        [
            {
                "early_state": early,
                "late_state": late,
                "country_count": hard_counts[(early, late)],
                "country_percent": hard_counts[(early, late)] / n * 100,
            }
            for early in JOINT_STATE_ORDER
            for late in JOINT_STATE_ORDER
        ]
    )
    expected = pd.DataFrame(
        [
            {
                "early_state": early,
                "late_state": late,
                "expected_country_mass": expected_counts[(early, late)],
                "expected_percent": expected_counts[(early, late)] / n * 100,
            }
            for early in JOINT_STATE_ORDER
            for late in JOINT_STATE_ORDER
        ]
    )
    if hard["country_count"].sum() != n:
        raise RuntimeError("Hard transition matrix failed closure")
    if not np.isclose(expected["expected_country_mass"].sum(), n):
        raise RuntimeError("Probabilistic transition matrix failed closure")
    return country, hard, expected


def build_state_summary(window_states: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for window, frame in window_states.groupby("window", sort=False):
        n = len(frame)
        for state in JOINT_STATE_ORDER:
            subset = frame[frame["deterministic_joint_state"].eq(state)]
            rows.append(
                {
                    "window": window,
                    "start_year": int(frame["start_year"].iloc[0]),
                    "end_year": int(frame["end_year"].iloc[0]),
                    "joint_state": state,
                    "country_count": int(len(subset)),
                    "country_percent": len(subset) / n * 100,
                    "median_assigned_probability": float(
                        subset["assigned_state_probability"].median()
                    )
                    if len(subset)
                    else np.nan,
                    "high_certainty_count": int(subset["high_certainty"].sum()),
                }
            )
    return pd.DataFrame(rows)


def summary_payload(protocol: dict, country: pd.DataFrame) -> dict[str, object]:
    high = country[country["high_certainty_both_windows"]]
    transitions = high[~high["hard_state_stable"]]
    strict = country[
        country["evidence_category"].eq("HIGH_CERTAINTY_LOW_STABILITY")
    ]
    low, high_ci = wilson_interval(len(transitions), len(high))
    strict_percent = len(strict) / len(high) * 100 if len(high) else np.nan
    both_child = country[
        country["early_under5_improved"] & country["late_under5_improved"]
    ]
    both_child_high = both_child[both_child["high_certainty_both_windows"]]
    both_child_transition = both_child_high[~both_child_high["hard_state_stable"]]
    child_low, child_high = wilson_interval(
        len(both_child_transition), len(both_child_high)
    )
    stability = country["temporal_stability_probability"]
    return {
        "schema_version": "1.0",
        "cohort_n": int(len(country)),
        "primary_windows": protocol["windows"],
        "high_certainty_both_windows_n": int(len(high)),
        "different_state_among_high_certainty_n": int(len(transitions)),
        "different_state_among_high_certainty_percent": float(
            len(transitions) / len(high) * 100 if len(high) else np.nan
        ),
        "different_state_wilson_95_low_percent": float(low * 100),
        "different_state_wilson_95_high_percent": float(high_ci * 100),
        "high_certainty_low_stability_n": int(len(strict)),
        "high_certainty_low_stability_percent_of_high_certainty": float(
            strict_percent
        ),
        "empirical_claim_level": empirical_claim_level(len(strict), len(high)),
        "temporal_stability_probability_median": float(stability.median()),
        "temporal_stability_probability_q1": float(stability.quantile(0.25)),
        "temporal_stability_probability_q3": float(stability.quantile(0.75)),
        "hard_early_late_agreement_n": int(country["hard_state_stable"].sum()),
        "hard_early_late_agreement_percent": float(
            country["hard_state_stable"].mean() * 100
        ),
        "both_periods_child_survival_improved_n": int(len(both_child)),
        "both_periods_child_improved_high_certainty_n": int(len(both_child_high)),
        "both_periods_child_improved_transition_n": int(len(both_child_transition)),
        "both_periods_child_improved_transition_percent": float(
            len(both_child_transition) / len(both_child_high) * 100
            if len(both_child_high)
            else np.nan
        ),
        "both_periods_child_improved_transition_wilson_95_low_percent": float(
            child_low * 100
        ),
        "both_periods_child_improved_transition_wilson_95_high_percent": float(
            child_high * 100
        ),
        "category_counts": country["evidence_category"].value_counts().to_dict(),
        "claim_boundary": protocol["claim_boundary"],
    }


def main() -> None:
    lock_result = validate_protocol()
    protocol = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
    ANALYSIS.mkdir(parents=True, exist_ok=True)
    observations = pd.read_csv(PROJECT / protocol["inputs"]["observations"]["path"])
    countries = pd.read_csv(
        PROJECT / protocol["inputs"]["locked_country_set"]["path"]
    )
    countries = countries[
        ["country_code", "country_name", "region", "income_group", "under5_1990", "under5_2023"]
    ].copy()
    if len(countries) != 138 or countries["country_code"].nunique() != 138:
        raise RuntimeError("Locked country cohort is not 138 unique countries")
    if not (countries["under5_2023"] < countries["under5_1990"]).all():
        raise RuntimeError("Locked cohort contains a country without overall child-survival gain")

    years = np.arange(1990, 2024)
    codes = countries.sort_values("country_code")["country_code"].tolist()
    wides = {
        "under5": indicator_wide(
            observations, protocol["indicators"]["under5"], codes, years
        ),
        "carbon": indicator_wide(
            observations,
            protocol["indicators"]["carbon_per_capita"],
            codes,
            years,
        ),
        "energy": indicator_wide(
            observations,
            protocol["indicators"]["energy_per_capita"],
            codes,
            years,
        ),
    }
    for name, wide in wides.items():
        if wide.isna().any().any() or (wide <= 0).any().any():
            raise RuntimeError(f"Primary {name} matrix is incomplete or non-positive")

    window_states = build_window_states(protocol, countries, wides)
    country, hard, expected = build_certainty_stability(protocol, window_states)
    state_summary = build_state_summary(window_states)
    summary = summary_payload(protocol, country)

    outputs = {
        "window_state_membership.csv": window_states,
        "country_certainty_stability.csv": country,
        "state_summary.csv": state_summary,
        "hard_transition_matrix.csv": hard,
        "probabilistic_transition_matrix.csv": expected,
    }
    paths = []
    for name, frame in outputs.items():
        path = ANALYSIS / name
        frame.to_csv(path, index=False)
        paths.append(path)
    summary_path = ANALYSIS / "primary_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    paths.append(summary_path)

    manifest = {
        "schema_version": "1.0",
        "status": "PASS",
        "protocol_sha256": lock_result["protocol_sha256"],
        "inputs": {
            item["path"]: sha256(PROJECT / item["path"])
            for item in protocol["inputs"].values()
        },
        "outputs": {
            str(path.relative_to(PACKAGE)): sha256(path) for path in paths
        },
        "software": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "primary_result": summary,
    }
    manifest_path = ANALYSIS / "analysis_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "countries": len(country),
                "window_rows": len(window_states),
                "high_certainty_both": summary["high_certainty_both_windows_n"],
                "different_state_high_certainty": summary[
                    "different_state_among_high_certainty_n"
                ],
                "strict_high_certainty_low_stability": summary[
                    "high_certainty_low_stability_n"
                ],
                "claim_level": summary["empirical_claim_level"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

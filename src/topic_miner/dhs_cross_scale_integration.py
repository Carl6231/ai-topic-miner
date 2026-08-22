"""Disclosure-safe DHS-to-national cross-scale triangulation."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def weighted_mean(values: pd.Series, weights: pd.Series) -> float:
    valid = values.notna() & weights.notna() & weights.gt(0)
    if not valid.any():
        return float("nan")
    return float(np.average(values.loc[valid], weights=weights.loc[valid]))


def directional_alignment(left_change: float, right_change: float) -> str:
    if not np.isfinite(left_change) or not np.isfinite(right_change):
        return "not_assessable"
    if left_change == 0 or right_change == 0:
        return "flat_or_mixed"
    return "aligned" if np.sign(left_change) == np.sign(right_change) else "mismatched"


def unadjusted_assignment_bound(
    survey: pd.DataFrame,
    assign_unknown_to: int,
) -> dict[str, float | int]:
    valid = survey["recent_diarrhoea"].notna() & survey["survey_weight"].gt(0)
    analysis = survey.loc[valid].copy()
    unknown = analysis["infrastructure_state_strict"].eq("unknown")
    assigned = analysis["double_gap_strict"].copy()
    assigned.loc[unknown] = assign_unknown_to
    prevalence_0 = weighted_mean(
        analysis.loc[assigned.eq(0), "recent_diarrhoea"],
        analysis.loc[assigned.eq(0), "survey_weight"],
    )
    prevalence_1 = weighted_mean(
        analysis.loc[assigned.eq(1), "recent_diarrhoea"],
        analysis.loc[assigned.eq(1), "survey_weight"],
    )
    return {
        "unknown_count": int(unknown.sum()),
        "assigned_non_double_count": int(assigned.eq(0).sum()),
        "assigned_double_count": int(assigned.eq(1).sum()),
        "weighted_non_double_prevalence": prevalence_0,
        "weighted_double_prevalence": prevalence_1,
        "unadjusted_risk_ratio": (
            prevalence_1 / prevalence_0
            if np.isfinite(prevalence_0) and prevalence_0 > 0
            else float("nan")
        ),
    }


def _spearman(left: pd.Series, right: pd.Series) -> dict[str, float | int | str]:
    valid = left.notna() & right.notna()
    return {
        "n": int(valid.sum()),
        "rho": (
            float(left.loc[valid].corr(right.loc[valid], method="spearman"))
            if valid.sum() >= 3
            else float("nan")
        ),
        "inference": "descriptive_only_nonindependent_country_survey_points",
    }


def build_cross_scale_triangulation(
    restricted_data_path: Path,
    survey_estimates_path: Path,
    national_panel_path: Path,
    output_dir: Path,
) -> dict[str, object]:
    data = pd.read_csv(restricted_data_path)
    estimates = pd.read_csv(survey_estimates_path)
    national = pd.read_csv(national_panel_path)

    survey_rows = []
    bound_rows = []
    for survey_id, survey in data.groupby("survey_id", sort=True):
        outcome_valid = survey["recent_diarrhoea"].notna()
        exposure_valid = survey["infrastructure_state_strict"].ne("unknown")
        ari_valid = survey["strict_ari_symptom"].notna()
        survey_rows.append(
            {
                "survey_id": survey_id,
                "country_code": survey["country_code"].iloc[0],
                "country_iso3": survey["country_iso3"].iloc[0],
                "survey_year": int(survey["survey_year"].iloc[0]),
                "eligible_count": len(survey),
                "weighted_diarrhoea_prevalence": weighted_mean(
                    survey.loc[outcome_valid, "recent_diarrhoea"],
                    survey.loc[outcome_valid, "survey_weight"],
                ),
                "weighted_strict_ari_prevalence": weighted_mean(
                    survey.loc[ari_valid, "strict_ari_symptom"],
                    survey.loc[ari_valid, "survey_weight"],
                ),
                "weighted_double_gap_prevalence": weighted_mean(
                    survey.loc[exposure_valid, "double_gap_strict"],
                    survey.loc[exposure_valid, "survey_weight"],
                ),
                "strict_exposure_known_proportion": float(exposure_valid.mean()),
            }
        )
        for assignment, assignment_label in (
            (0, "all_unknown_to_non_double"),
            (1, "all_unknown_to_double"),
        ):
            bound_rows.append(
                {
                    "survey_id": survey_id,
                    "country_code": survey["country_code"].iloc[0],
                    "country_iso3": survey["country_iso3"].iloc[0],
                    "survey_year": int(survey["survey_year"].iloc[0]),
                    "scenario": assignment_label,
                    **unadjusted_assignment_bound(survey, assignment),
                    "interpretation": (
                        "unadjusted classification-extreme diagnostic; "
                        "not an adjusted or causal bound"
                    ),
                }
            )
    survey_summary = pd.DataFrame(survey_rows)
    assignment_bounds = pd.DataFrame(bound_rows)

    primary = estimates.loc[
        estimates["model_id"].eq("primary_strict_v022")
        & estimates["status"].eq("PASS"),
        ["survey_id", "log_pr", "se", "pr", "ci_low", "ci_high"],
    ].rename(
        columns={
            "log_pr": "primary_log_pr",
            "se": "primary_log_pr_se",
            "pr": "primary_pr",
            "ci_low": "primary_pr_ci_low",
            "ci_high": "primary_pr_ci_high",
        }
    )
    survey_summary = survey_summary.merge(primary, on="survey_id", how="left")

    selected_national = national.loc[
        national["country_code"].isin(survey_summary["country_iso3"])
        & national["year"].between(2000, 2021)
    ].copy()
    mortality = selected_national.pivot_table(
        index=["country_code", "year"],
        columns="cause_slug",
        values="under5_death_rate_per_100k",
        aggfunc="first",
    ).reset_index()
    mortality = mortality.rename(
        columns={
            "country_code": "country_iso3",
            "diarrhoeal_diseases": "diarrhoeal_death_rate_per_100k",
            "lower_respiratory_infections": "lri_death_rate_per_100k",
        }
    )
    services = (
        selected_national.loc[selected_national["cause_code"].eq(110)]
        .drop_duplicates(["country_code", "year"])
        .rename(columns={"country_code": "country_iso3"})
    )
    services["national_wash_basic_access"] = services[
        ["basic_drinking_water", "basic_sanitation"]
    ].mean(axis=1, skipna=False)
    services["national_energy_access"] = services[
        ["clean_cooking_access", "electricity_access"]
    ].mean(axis=1, skipna=False)
    services["national_dual_service_access"] = services[
        [
            "basic_drinking_water",
            "basic_sanitation",
            "clean_cooking_access",
            "electricity_access",
        ]
    ].mean(axis=1, skipna=False)
    services["national_dual_service_gap"] = (
        100 - services["national_dual_service_access"]
    )
    national_wide = services[
        [
            "country_iso3",
            "year",
            "country_name",
            "basic_drinking_water",
            "basic_sanitation",
            "clean_cooking_access",
            "electricity_access",
            "national_wash_basic_access",
            "national_energy_access",
            "national_dual_service_access",
            "national_dual_service_gap",
            "fertility_rate",
            "health_spending_gdp_percent",
            "female_secondary_enrollment_lagged",
        ]
    ].merge(mortality, on=["country_iso3", "year"], how="left")

    matched = survey_summary.merge(
        national_wide,
        left_on=["country_iso3", "survey_year"],
        right_on=["country_iso3", "year"],
        how="left",
        validate="many_to_one",
    )
    matched["national_match_year_difference"] = (
        matched["year"] - matched["survey_year"]
    )

    interval_rows = []
    for country_iso3, country in matched.groupby("country_iso3", sort=True):
        country = country.sort_values("survey_year").reset_index(drop=True)
        for index in range(1, len(country)):
            earlier = country.iloc[index - 1]
            later = country.iloc[index]
            household_gap_change = (
                later["weighted_double_gap_prevalence"]
                - earlier["weighted_double_gap_prevalence"]
            )
            national_gap_change = (
                later["national_dual_service_gap"]
                - earlier["national_dual_service_gap"]
            )
            household_diarrhoea_change = (
                later["weighted_diarrhoea_prevalence"]
                - earlier["weighted_diarrhoea_prevalence"]
            )
            national_diarrhoea_mortality_change = (
                later["diarrhoeal_death_rate_per_100k"]
                - earlier["diarrhoeal_death_rate_per_100k"]
            )
            interval_rows.append(
                {
                    "country_iso3": country_iso3,
                    "country_code": later["country_code"],
                    "start_survey_id": earlier["survey_id"],
                    "end_survey_id": later["survey_id"],
                    "start_year": int(earlier["survey_year"]),
                    "end_year": int(later["survey_year"]),
                    "household_double_gap_change": household_gap_change,
                    "national_dual_service_gap_change": national_gap_change,
                    "infrastructure_direction": directional_alignment(
                        household_gap_change, national_gap_change
                    ),
                    "household_diarrhoea_prevalence_change": household_diarrhoea_change,
                    "national_diarrhoeal_death_rate_change": (
                        national_diarrhoea_mortality_change
                    ),
                    "outcome_direction": directional_alignment(
                        household_diarrhoea_change,
                        national_diarrhoea_mortality_change,
                    ),
                }
            )
    intervals = pd.DataFrame(interval_rows)

    trajectory_rows = []
    for country_iso3, country_national in national_wide.groupby(
        "country_iso3", sort=True
    ):
        country_national = country_national.sort_values("year")
        start = country_national.loc[country_national["year"].eq(2000)]
        end = country_national.loc[country_national["year"].eq(2021)]
        household = matched.loc[
            matched["country_iso3"].eq(country_iso3)
        ].sort_values("survey_year")
        if start.empty or end.empty or household.empty:
            continue
        trajectory_rows.append(
            {
                "country_iso3": country_iso3,
                "country_name": household["country_name"].iloc[0],
                "first_survey_year": int(household["survey_year"].iloc[0]),
                "last_survey_year": int(household["survey_year"].iloc[-1]),
                "household_double_gap_change_first_to_last_survey": (
                    household["weighted_double_gap_prevalence"].iloc[-1]
                    - household["weighted_double_gap_prevalence"].iloc[0]
                ),
                "household_diarrhoea_change_first_to_last_survey": (
                    household["weighted_diarrhoea_prevalence"].iloc[-1]
                    - household["weighted_diarrhoea_prevalence"].iloc[0]
                ),
                "national_dual_service_gap_change_2000_2021": (
                    end["national_dual_service_gap"].iloc[0]
                    - start["national_dual_service_gap"].iloc[0]
                ),
                "diarrhoeal_death_rate_change_2000_2021": (
                    end["diarrhoeal_death_rate_per_100k"].iloc[0]
                    - start["diarrhoeal_death_rate_per_100k"].iloc[0]
                ),
                "lri_death_rate_change_2000_2021": (
                    end["lri_death_rate_per_100k"].iloc[0]
                    - start["lri_death_rate_per_100k"].iloc[0]
                ),
            }
        )
    trajectories = pd.DataFrame(trajectory_rows)

    correlations = {
        "household_double_gap_vs_national_service_gap": _spearman(
            matched["weighted_double_gap_prevalence"],
            matched["national_dual_service_gap"],
        ),
        "household_diarrhoea_vs_national_diarrhoeal_mortality": _spearman(
            matched["weighted_diarrhoea_prevalence"],
            matched["diarrhoeal_death_rate_per_100k"],
        ),
        "household_strict_ari_vs_national_lri_mortality": _spearman(
            matched["weighted_strict_ari_prevalence"],
            matched["lri_death_rate_per_100k"],
        ),
        "primary_log_pr_vs_national_diarrhoeal_mortality": _spearman(
            matched["primary_log_pr"],
            matched["diarrhoeal_death_rate_per_100k"],
        ),
    }
    summary = {
        "status": "PASS_CROSS_SCALE_TRIANGULATION",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "claim_boundary": (
            "Descriptive cross-scale consistency only; no ecological, causal, "
            "mediation, attributable-death or policy-effect inference."
        ),
        "matched_survey_count": len(matched),
        "matched_primary_effect_count": int(matched["primary_pr"].notna().sum()),
        "exact_national_year_matches": int(
            matched["national_match_year_difference"].eq(0).sum()
        ),
        "interval_count": len(intervals),
        "infrastructure_aligned_intervals": int(
            intervals["infrastructure_direction"].eq("aligned").sum()
        ),
        "outcome_aligned_intervals": int(
            intervals["outcome_direction"].eq("aligned").sum()
        ),
        "correlations": correlations,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    matched_path = output_dir / "survey_cross_scale_match.csv"
    intervals_path = output_dir / "interval_concordance.csv"
    trajectories_path = output_dir / "country_trajectory_summary.csv"
    assignment_bounds_path = output_dir / "unknown_exposure_assignment_bounds.csv"
    summary_path = output_dir / "cross_scale_summary.json"
    matched.to_csv(matched_path, index=False)
    intervals.to_csv(intervals_path, index=False)
    trajectories.to_csv(trajectories_path, index=False)
    assignment_bounds.to_csv(assignment_bounds_path, index=False)
    summary["hashes"] = {
        "restricted_data_sha256": _sha256(restricted_data_path),
        "survey_estimates_sha256": _sha256(survey_estimates_path),
        "national_panel_sha256": _sha256(national_panel_path),
        "survey_cross_scale_match_sha256": _sha256(matched_path),
        "interval_concordance_sha256": _sha256(intervals_path),
        "country_trajectory_summary_sha256": _sha256(trajectories_path),
        "unknown_exposure_assignment_bounds_sha256": _sha256(
            assignment_bounds_path
        ),
    }
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary

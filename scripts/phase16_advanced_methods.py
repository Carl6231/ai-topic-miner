"""Run the advanced trajectory, validation, decomposition, and model analyses.

The primary output remains descriptive. The policy component is governed by a
separate identifiability gate and never turns a failed design into a causal
estimate.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from jsonschema import Draft202012Validator
from scipy import stats
from sklearn import __version__ as sklearn_version
from sklearn.metrics import confusion_matrix


PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "src"))

from topic_miner.advanced_methods import (  # noqa: E402
    DEFAULT_STABLE_FRACTION,
    JOINT_STATE_ORDER,
    benchmark_joint_methods,
    block_bootstrap_membership,
    compare_rule_and_mixture,
    dominant_component,
    fit_segmented_trajectory,
    fit_trajectory_mixture,
    joint_state,
    kaya_lmdi_per_capita,
    method_agreement_table,
    recovery_metrics,
    two_way_demean,
)


OBSERVATIONS = PROJECT / "data/processed/observations.csv"
METADATA = PROJECT / "data/processed/country_metadata.csv"
V12_COUNTRIES = (
    PROJECT
    / "reports/manuscript_package_v12_novelty_revision/analysis/country_level_joint_phenotypes.csv"
)
NATURAL_EARTH = PROJECT / "data/raw/natural_earth/ne_10m_admin_0_countries.zip"
PACKAGE = PROJECT / "reports/manuscript_package_v13_method_revision"
ANALYSIS = PACKAGE / "analysis"
FIGURES = PACKAGE / "figures"
TABLES = PACKAGE / "tables"
SCHEMA = PROJECT / "schemas/advanced_country_audit.schema.json"

YEARS = np.arange(1990, 2024)
BOOTSTRAP_REPLICATES = 400
BOOTSTRAP_BLOCK_LENGTH = 4
SIMULATION_REPLICATES_PER_SCENARIO = 300
RANDOM_SEED = 20260717

INDICATORS = {
    "under5": "SH.DYN.MORT",
    "co2_pc": "EN.GHG.CO2.PC.CE.AR5",
    "energy_pc": "EG.USE.PCAP.KG.OE",
    "gdp_pc": "NY.GDP.PCAP.PP.KD",
    "fertility": "SP.DYN.TFRT.IN",
}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(frame: pd.DataFrame, name: str) -> Path:
    destination = ANALYSIS / name
    frame.to_csv(destination, index=False)
    return destination


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    observations = pd.read_csv(OBSERVATIONS)
    metadata = pd.read_csv(METADATA)
    primary = pd.read_csv(V12_COUNTRIES)
    if len(primary) != 138 or primary["country_code"].nunique() != 138:
        raise RuntimeError("The locked primary country set is not 138 unique countries")
    return observations, metadata, primary


def indicator_wide(
    observations: pd.DataFrame,
    indicator_id: str,
    country_codes: list[str],
) -> pd.DataFrame:
    frame = observations[
        (observations["indicator_id"] == indicator_id)
        & observations["country_code"].isin(country_codes)
        & observations["year"].between(int(YEARS.min()), int(YEARS.max()))
    ]
    wide = frame.pivot(index="country_code", columns="year", values="value")
    return wide.reindex(index=country_codes, columns=YEARS)


def build_core_wides(
    observations: pd.DataFrame,
    country_codes: list[str],
) -> dict[str, pd.DataFrame]:
    wides = {
        name: indicator_wide(observations, indicator_id, country_codes)
        for name, indicator_id in INDICATORS.items()
    }
    for name in ["under5", "co2_pc", "energy_pc", "fertility"]:
        missing = int(wides[name].isna().sum().sum())
        if missing:
            raise RuntimeError(f"Core annual trajectory {name} has {missing} missing cells")
    return wides


def fit_country_trajectories(
    primary: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    trajectory_rows: list[dict[str, object]] = []
    bootstrap_rows: list[dict[str, object]] = []
    benchmark_rows: list[dict[str, object]] = []

    for country_index, record in primary.sort_values("country_code").reset_index(drop=True).iterrows():
        code = str(record["country_code"])
        carbon = wides["co2_pc"].loc[code].to_numpy(float)
        energy = wides["energy_pc"].loc[code].to_numpy(float)
        carbon_fit = fit_segmented_trajectory(YEARS, carbon)
        energy_fit = fit_segmented_trajectory(YEARS, energy)
        main_joint = joint_state(carbon_fit.state, energy_fit.state)
        trajectory_rows.append(
            {
                "country_code": code,
                "country_name": record["country_name"],
                "region": record["region"],
                "income_group": record["income_group"],
                "main_joint_state": main_joint,
                **carbon_fit.audit_fields("co2"),
                **energy_fit.audit_fields("energy"),
            }
        )

        seed = RANDOM_SEED + country_index * 1009
        bootstrap = block_bootstrap_membership(
            YEARS,
            carbon,
            energy,
            replicates=BOOTSTRAP_REPLICATES,
            block_length=BOOTSTRAP_BLOCK_LENGTH,
            random_state=seed,
        )
        bootstrap_rows.append(
            {
                "country_code": code,
                "country_name": record["country_name"],
                "main_joint_state": main_joint,
                **bootstrap,
            }
        )

        classifications = benchmark_joint_methods(YEARS, carbon, energy)
        benchmark_rows.append(
            {
                "country_code": code,
                "country_name": record["country_name"],
                **classifications,
            }
        )

    return (
        pd.DataFrame(trajectory_rows),
        pd.DataFrame(bootstrap_rows),
        pd.DataFrame(benchmark_rows),
    )


def classify_window(
    years: np.ndarray,
    carbon: np.ndarray,
    energy: np.ndarray,
) -> str:
    carbon_fit = fit_segmented_trajectory(years, carbon)
    energy_fit = fit_segmented_trajectory(years, energy)
    return joint_state(carbon_fit.state, energy_fit.state)


def time_validation(
    primary: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
    main_trajectories: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    windows = {
        "early_1990_2006": (1990, 2006),
        "late_2007_2023": (2007, 2023),
        "start_1995": (1995, 2023),
        "start_2000": (2000, 2023),
        "start_2005": (2005, 2023),
        "start_2010": (2010, 2023),
        "end_2010": (1990, 2010),
        "end_2015": (1990, 2015),
        "end_2020": (1990, 2020),
    }
    main_map = main_trajectories.set_index("country_code")["main_joint_state"]
    rows: list[dict[str, object]] = []
    for record in primary.sort_values("country_code").itertuples():
        code = str(record.country_code)
        for name, (start, end) in windows.items():
            mask = (YEARS >= start) & (YEARS <= end)
            state = classify_window(
                YEARS[mask],
                wides["co2_pc"].loc[code].to_numpy(float)[mask],
                wides["energy_pc"].loc[code].to_numpy(float)[mask],
            )
            rows.append(
                {
                    "country_code": code,
                    "country_name": record.country_name,
                    "window": name,
                    "start_year": start,
                    "end_year": end,
                    "joint_state": state,
                    "full_window_joint_state": main_map[code],
                    "agrees_with_full_window": state == main_map[code],
                }
            )
    country = pd.DataFrame(rows)
    summary = (
        country.groupby(["window", "start_year", "end_year"], as_index=False)
        .agg(
            n_countries=("country_code", "size"),
            agreement_with_full_percent=("agrees_with_full_window", lambda x: x.mean() * 100),
        )
        .sort_values(["start_year", "end_year"])
    )

    early = country[country["window"] == "early_1990_2006"].set_index("country_code")
    late = country[country["window"] == "late_2007_2023"].set_index("country_code")
    split_agreement = float((early["joint_state"] == late["joint_state"]).mean() * 100)
    summary = pd.concat(
        [
            summary,
            pd.DataFrame(
                [
                    {
                        "window": "early_vs_late_split",
                        "start_year": 1990,
                        "end_year": 2023,
                        "n_countries": len(early),
                        "agreement_with_full_percent": split_agreement,
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    return country, summary


def _simulate_log_trajectory(
    state: str,
    has_breakpoint: bool,
    rng: np.random.Generator,
) -> tuple[np.ndarray, int | None]:
    n = len(YEARS)
    time = np.arange(n)
    if state == "stable":
        total_change = float(rng.uniform(-0.035, 0.035))
    else:
        magnitude = float(rng.choice([rng.uniform(0.08, 0.19), rng.uniform(0.22, 0.48), rng.uniform(0.55, 0.90)]))
        total_change = magnitude if state == "rise" else -magnitude
    if not has_breakpoint:
        return total_change * time / (n - 1), None

    breakpoint_index = int(rng.integers(10, 24))
    first_change = 0.18 if state in {"decline", "stable"} else -0.18
    if state == "stable":
        second_change = total_change - first_change
    else:
        second_change = total_change - first_change
    values = np.empty(n)
    values[: breakpoint_index + 1] = np.linspace(0.0, first_change, breakpoint_index + 1)
    values[breakpoint_index:] = np.linspace(first_change, total_change, n - breakpoint_index)
    return values, int(YEARS[breakpoint_index])


def _ar1_pair(n: int, sigma: float, rho: float, rng: np.random.Generator) -> np.ndarray:
    covariance = np.array([[1.0, 0.35], [0.35, 1.0]]) * sigma**2
    innovations = rng.multivariate_normal(np.zeros(2), covariance, size=n)
    output = np.zeros((n, 2))
    for index in range(1, n):
        output[index] = rho * output[index - 1] + innovations[index]
    return output


def simulation_recovery() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    scenarios = [
        ("low_noise_complete", 0.025, 0.0),
        ("medium_noise_complete", 0.055, 0.0),
        ("high_noise_complete", 0.090, 0.0),
        ("low_noise_10pct_missing", 0.025, 0.10),
        ("medium_noise_10pct_missing", 0.055, 0.10),
        ("high_noise_20pct_missing", 0.090, 0.20),
    ]
    rng = np.random.default_rng(RANDOM_SEED + 400000)
    records: list[dict[str, object]] = []
    breakpoint_records: list[dict[str, object]] = []
    for scenario, noise, missing_fraction in scenarios:
        for replicate in range(SIMULATION_REPLICATES_PER_SCENARIO):
            carbon_state = str(rng.choice(["decline", "stable", "rise"]))
            energy_state = str(rng.choice(["decline", "stable", "rise"]))
            carbon_break = bool(rng.integers(0, 2))
            energy_break = bool(rng.integers(0, 2))
            carbon_signal, carbon_break_year = _simulate_log_trajectory(carbon_state, carbon_break, rng)
            energy_signal, energy_break_year = _simulate_log_trajectory(energy_state, energy_break, rng)
            noise_pair = _ar1_pair(len(YEARS), noise, 0.55, rng)
            carbon = np.exp(2.0 + carbon_signal + noise_pair[:, 0])
            energy = np.exp(7.0 + energy_signal + noise_pair[:, 1])
            years = YEARS.copy()
            if missing_fraction:
                removable = np.arange(1, len(YEARS) - 1)
                remove_n = int(round(len(YEARS) * missing_fraction))
                removed = rng.choice(removable, size=remove_n, replace=False)
                keep = np.ones(len(YEARS), dtype=bool)
                keep[removed] = False
                years = years[keep]
                carbon = carbon[keep]
                energy = energy[keep]

            classifications = benchmark_joint_methods(years, carbon, energy)
            truth = joint_state(carbon_state, energy_state)
            for method, predicted in classifications.items():
                records.append(
                    {
                        "scenario": scenario,
                        "replicate": replicate,
                        "method": method,
                        "true_joint_state": truth,
                        "predicted_joint_state": predicted,
                        "correct": predicted == truth,
                    }
                )

            carbon_fit = fit_segmented_trajectory(years, carbon)
            energy_fit = fit_segmented_trajectory(years, energy)
            for dimension, truth_break, truth_year, fitted in [
                ("carbon", carbon_break, carbon_break_year, carbon_fit),
                ("energy", energy_break, energy_break_year, energy_fit),
            ]:
                detected = fitted.model == "segmented"
                breakpoint_records.append(
                    {
                        "scenario": scenario,
                        "replicate": replicate,
                        "dimension": dimension,
                        "true_breakpoint": truth_break,
                        "detected_breakpoint": detected,
                        "true_breakpoint_year": truth_year,
                        "estimated_breakpoint_year": fitted.breakpoint_year,
                        "absolute_year_error": (
                            abs(fitted.breakpoint_year - truth_year)
                            if detected and truth_break and truth_year is not None
                            else np.nan
                        ),
                    }
                )

    raw = pd.DataFrame(records)
    summaries: list[dict[str, object]] = []
    for (scenario, method), group in raw.groupby(["scenario", "method"]):
        metrics = recovery_metrics(group["true_joint_state"], group["predicted_joint_state"])
        summaries.append(
            {
                "scenario": scenario,
                "method": method,
                "n_simulations": len(group),
                **metrics,
            }
        )
    breakpoint_frame = pd.DataFrame(breakpoint_records)
    breakpoint_summary: list[dict[str, object]] = []
    for scenario, group in breakpoint_frame.groupby("scenario"):
        truth = group["true_breakpoint"].astype(bool).to_numpy()
        detected = group["detected_breakpoint"].astype(bool).to_numpy()
        tp = int(np.sum(truth & detected))
        fp = int(np.sum(~truth & detected))
        fn = int(np.sum(truth & ~detected))
        errors = group.loc[truth & detected, "absolute_year_error"].dropna()
        breakpoint_summary.append(
            {
                "scenario": scenario,
                "n_dimension_trajectories": len(group),
                "breakpoint_sensitivity": tp / (tp + fn) if tp + fn else np.nan,
                "breakpoint_positive_predictive_value": tp / (tp + fp) if tp + fp else np.nan,
                "median_absolute_breakpoint_year_error": float(errors.median()) if len(errors) else np.nan,
            }
        )
    summary = pd.DataFrame(summaries).merge(
        pd.DataFrame(breakpoint_summary), on="scenario", how="left"
    )
    return raw, breakpoint_frame, summary


def kaya_decomposition(
    primary: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
    trajectories: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    main_map = trajectories.set_index("country_code")["main_joint_state"]
    rows: list[dict[str, object]] = []
    for record in primary.sort_values("country_code").itertuples():
        code = str(record.country_code)
        values = {
            "carbon_first": wides["co2_pc"].loc[code, 1990],
            "carbon_last": wides["co2_pc"].loc[code, 2023],
            "energy_first": wides["energy_pc"].loc[code, 1990],
            "energy_last": wides["energy_pc"].loc[code, 2023],
            "gdp_first": wides["gdp_pc"].loc[code, 1990],
            "gdp_last": wides["gdp_pc"].loc[code, 2023],
        }
        if any(pd.isna(value) or value <= 0 for value in values.values()):
            continue
        result = kaya_lmdi_per_capita(**values)
        component_columns = [
            "affluence_contribution",
            "energy_intensity_contribution",
            "carbon_intensity_contribution",
        ]
        rows.append(
            {
                "country_code": code,
                "country_name": record.country_name,
                "main_joint_state": main_map[code],
                **result,
                "dominant_absolute_component": dominant_component(pd.Series(result), component_columns),
            }
        )
    country = pd.DataFrame(rows)
    summary_rows: list[dict[str, object]] = []
    for state, group in country.groupby("main_joint_state"):
        row: dict[str, object] = {"main_joint_state": state, "n_countries": len(group)}
        for column in [
            "observed_co2_pc_change",
            "affluence_contribution",
            "energy_intensity_contribution",
            "carbon_intensity_contribution",
            "closure_error",
        ]:
            row[f"{column}_median"] = float(group[column].median())
            row[f"{column}_q1"] = float(group[column].quantile(0.25))
            row[f"{column}_q3"] = float(group[column].quantile(0.75))
        summary_rows.append(row)
    return country, pd.DataFrame(summary_rows)


def build_panel(wides: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: list[pd.DataFrame] = []
    for name, wide in wides.items():
        stacked = wide.rename_axis(index="country_code", columns="year").stack(
            future_stack=True
        )
        rows.append(stacked.rename(name))
    panel = pd.concat(rows, axis=1).reset_index()
    for name in ["under5", "co2_pc", "energy_pc", "gdp_pc"]:
        panel[f"log_{name}"] = np.where(panel[name] > 0, np.log(panel[name]), np.nan)
    panel["year_centered"] = panel["year"] - 2006.5
    return panel.sort_values(["country_code", "year"]).reset_index(drop=True)


def fit_panel_models(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, object], pd.DataFrame]:
    import statsmodels
    import statsmodels.formula.api as smf
    from patsy import dmatrix
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    specifications = {
        "two_way_fe_core": {
            "formula": "log_under5 ~ log_co2_pc + log_energy_pc + C(country_code) + C(year)",
            "variables": ["log_under5", "log_co2_pc", "log_energy_pc"],
            "terms": ["log_co2_pc", "log_energy_pc"],
        },
        "two_way_fe_adjusted": {
            "formula": "log_under5 ~ log_co2_pc + log_energy_pc + log_gdp_pc + fertility + C(country_code) + C(year)",
            "variables": ["log_under5", "log_co2_pc", "log_energy_pc", "log_gdp_pc", "fertility"],
            "terms": ["log_co2_pc", "log_energy_pc", "log_gdp_pc", "fertility"],
        },
    }
    result_rows: list[dict[str, object]] = []
    diagnostic_rows: list[dict[str, object]] = []
    for name, specification in specifications.items():
        frame = panel.dropna(subset=specification["variables"]).copy()
        model = smf.ols(specification["formula"], data=frame).fit(
            cov_type="cluster", cov_kwds={"groups": frame["country_code"]}
        )
        confidence = model.conf_int()
        for term in specification["terms"]:
            result_rows.append(
                {
                    "model": name,
                    "term": term,
                    "estimate": float(model.params[term]),
                    "standard_error": float(model.bse[term]),
                    "ci_low": float(confidence.loc[term, 0]),
                    "ci_high": float(confidence.loc[term, 1]),
                    "p_value": float(model.pvalues[term]),
                    "n_observations": int(model.nobs),
                    "n_countries": int(frame["country_code"].nunique()),
                }
            )
        demeaned = two_way_demean(frame, specification["variables"])
        y_total = float(np.sum(demeaned["log_under5"] ** 2))
        within_r2 = 1 - float(np.sum(model.resid**2)) / y_total
        jb_stat, jb_p, skew, kurtosis = stats.jarque_bera(model.resid), None, None, None
        if hasattr(jb_stat, "statistic"):
            jb_p = float(jb_stat.pvalue)
            jb_value = float(jb_stat.statistic)
            skew = float(stats.skew(model.resid))
            kurtosis = float(stats.kurtosis(model.resid, fisher=False))
        else:
            jb_value = float(jb_stat[0])
            jb_p = float(jb_stat[1])
            skew = float(jb_stat[2])
            kurtosis = float(jb_stat[3])
        bp_stat, bp_p, _, _ = het_breuschpagan(model.resid, model.model.exog)
        lag_correlations = []
        residual_frame = frame[["country_code", "year"]].copy()
        residual_frame["residual"] = model.resid.to_numpy()
        for _, group in residual_frame.groupby("country_code"):
            correlation = group["residual"].autocorr(lag=1)
            if pd.notna(correlation):
                lag_correlations.append(float(correlation))
        diagnostic_rows.extend(
            [
                {"model": name, "diagnostic": "within_r_squared", "value": within_r2, "p_value": np.nan},
                {"model": name, "diagnostic": "jarque_bera", "value": jb_value, "p_value": jb_p},
                {"model": name, "diagnostic": "residual_skew", "value": skew, "p_value": np.nan},
                {"model": name, "diagnostic": "residual_kurtosis", "value": kurtosis, "p_value": np.nan},
                {"model": name, "diagnostic": "breusch_pagan", "value": float(bp_stat), "p_value": float(bp_p)},
                {
                    "model": name,
                    "diagnostic": "median_country_residual_lag1_correlation",
                    "value": float(np.median(lag_correlations)),
                    "p_value": np.nan,
                },
            ]
        )
        vif_values = demeaned[specification["terms"]].dropna().to_numpy()
        for index, term in enumerate(specification["terms"]):
            diagnostic_rows.append(
                {
                    "model": name,
                    "diagnostic": f"within_vif_{term}",
                    "value": float(variance_inflation_factor(vif_values, index)),
                    "p_value": np.nan,
                }
            )

    difference = panel.sort_values(["country_code", "year"]).copy()
    for column in ["log_under5", "log_co2_pc", "log_energy_pc"]:
        difference[f"d_{column}"] = difference.groupby("country_code")[column].diff()
    difference = difference.dropna(
        subset=["d_log_under5", "d_log_co2_pc", "d_log_energy_pc"]
    )
    difference_model = smf.ols(
        "d_log_under5 ~ d_log_co2_pc + d_log_energy_pc + C(year)", data=difference
    ).fit(cov_type="cluster", cov_kwds={"groups": difference["country_code"]})
    difference_ci = difference_model.conf_int()
    for term in ["d_log_co2_pc", "d_log_energy_pc"]:
        result_rows.append(
            {
                "model": "first_difference",
                "term": term,
                "estimate": float(difference_model.params[term]),
                "standard_error": float(difference_model.bse[term]),
                "ci_low": float(difference_ci.loc[term, 0]),
                "ci_high": float(difference_ci.loc[term, 1]),
                "p_value": float(difference_model.pvalues[term]),
                "n_observations": int(difference_model.nobs),
                "n_countries": int(difference["country_code"].nunique()),
            }
        )

    gamm_frame = panel.dropna(
        subset=["log_under5", "log_co2_pc", "log_energy_pc", "log_gdp_pc", "fertility"]
    ).copy()
    full_formula = (
        "log_under5 ~ bs(log_co2_pc, df=4, degree=3) + "
        "bs(log_energy_pc, df=4, degree=3) + "
        "bs(year_centered, df=5, degree=3) + log_gdp_pc + fertility"
    )
    reduced_formula = (
        "log_under5 ~ bs(year_centered, df=5, degree=3) + log_gdp_pc + fertility"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        full_gamm = smf.mixedlm(
            full_formula,
            gamm_frame,
            groups=gamm_frame["country_code"],
            re_formula="1",
        ).fit(reml=False, method="lbfgs", maxiter=600, disp=False)
        reduced_gamm = smf.mixedlm(
            reduced_formula,
            gamm_frame,
            groups=gamm_frame["country_code"],
            re_formula="1",
        ).fit(reml=False, method="lbfgs", maxiter=600, disp=False)
    lr_stat = max(0.0, 2 * (full_gamm.llf - reduced_gamm.llf))
    lr_df = int(len(full_gamm.fe_params) - len(reduced_gamm.fe_params))
    gamm_summary = {
        "model": "cubic_regression_spline_gamm_random_country_intercept",
        "n_observations": int(full_gamm.nobs),
        "n_countries": int(gamm_frame["country_code"].nunique()),
        "converged": bool(full_gamm.converged),
        "log_likelihood": float(full_gamm.llf),
        "aic": float(full_gamm.aic),
        "bic": float(full_gamm.bic),
        "random_intercept_variance": float(full_gamm.cov_re.iloc[0, 0]),
        "residual_variance": float(full_gamm.scale),
        "exposure_smooth_likelihood_ratio": float(lr_stat),
        "exposure_smooth_degrees_of_freedom": lr_df,
        "exposure_smooth_p_value": float(stats.chi2.sf(lr_stat, lr_df)),
        "statsmodels_version": statsmodels.__version__,
        "interpretation_boundary": "Associational GAMM; random intercept and smooth functions do not identify causal effects.",
    }

    grid_size = 100
    median_values = {
        "log_co2_pc": float(gamm_frame["log_co2_pc"].median()),
        "log_energy_pc": float(gamm_frame["log_energy_pc"].median()),
        "year_centered": 0.0,
        "log_gdp_pc": float(gamm_frame["log_gdp_pc"].median()),
        "fertility": float(gamm_frame["fertility"].median()),
        "country_code": str(gamm_frame["country_code"].iloc[0]),
    }
    curves: list[pd.DataFrame] = []
    for exposure in ["log_co2_pc", "log_energy_pc"]:
        low, high = gamm_frame[exposure].quantile([0.02, 0.98])
        grid = np.linspace(float(low), float(high), grid_size)
        prediction_frame = pd.DataFrame(
            {key: [value] * grid_size for key, value in median_values.items()}
        )
        prediction_frame[exposure] = grid
        predicted = full_gamm.predict(prediction_frame)
        curves.append(
            pd.DataFrame(
                {
                    "exposure": exposure,
                    "exposure_log_value": grid,
                    "exposure_original_value": np.exp(grid),
                    "predicted_log_under5": predicted,
                    "predicted_under5": np.exp(predicted),
                }
            )
        )
    return (
        pd.DataFrame(result_rows),
        pd.DataFrame(diagnostic_rows),
        gamm_summary,
        pd.concat(curves, ignore_index=True),
    )


def mixture_analysis(
    wides: dict[str, pd.DataFrame],
    trajectories: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, object], pd.DataFrame]:
    assignments, selection, metadata = fit_trajectory_mixture(
        wides["co2_pc"], wides["energy_pc"]
    )
    merged = assignments.merge(
        trajectories[["country_code", "country_name", "main_joint_state"]],
        on="country_code",
        how="left",
        validate="one_to_one",
    )
    comparison = compare_rule_and_mixture(
        merged["main_joint_state"], merged["mixture_class"]
    )
    metadata = {**metadata, **comparison}
    profile_rows: list[dict[str, object]] = []
    for mixture_class, group in merged.groupby("mixture_class"):
        codes = group["country_code"].tolist()
        for year in YEARS:
            carbon_ratio = np.log(
                wides["co2_pc"].loc[codes, year]
                / wides["co2_pc"].loc[codes, 1990]
            )
            energy_ratio = np.log(
                wides["energy_pc"].loc[codes, year]
                / wides["energy_pc"].loc[codes, 1990]
            )
            profile_rows.append(
                {
                    "mixture_class": int(mixture_class),
                    "year": int(year),
                    "n_countries": len(codes),
                    "median_carbon_log_ratio": float(carbon_ratio.median()),
                    "median_energy_log_ratio": float(energy_ratio.median()),
                }
            )
    return merged, selection, metadata, pd.DataFrame(profile_rows)


def spatial_analysis(
    primary: pd.DataFrame,
    trajectories: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, object]]:
    import esda
    import geopandas as gpd
    import libpysal
    import spreg
    from scipy.sparse.csgraph import minimum_spanning_tree

    geography = gpd.read_file(f"zip://{NATURAL_EARTH}")
    geography = geography[geography["ADM0_A3"].isin(primary["country_code"])].copy()
    if geography["ADM0_A3"].nunique() != 138:
        raise RuntimeError("Natural Earth did not match all 138 primary countries")
    geography = geography.drop_duplicates("ADM0_A3").set_index("ADM0_A3")
    projected = geography.to_crs("EPSG:6933")
    points_projected = projected.geometry.representative_point()
    lonlat = gpd.GeoSeries(points_projected, crs="EPSG:6933").to_crs("EPSG:4326")
    radians = np.radians(np.column_stack([lonlat.y, lonlat.x]))
    latitude = radians[:, 0, None]
    longitude = radians[:, 1, None]
    delta_latitude = latitude - latitude.T
    delta_longitude = longitude - longitude.T
    haversine = (
        np.sin(delta_latitude / 2) ** 2
        + np.cos(latitude) * np.cos(latitude.T) * np.sin(delta_longitude / 2) ** 2
    )
    angular_distance = 2 * np.arcsin(np.sqrt(np.clip(haversine, 0, 1)))
    np.fill_diagonal(angular_distance, 0)
    selected_k = 4
    neighbours = {index: set() for index in range(len(geography))}
    for index in range(len(geography)):
        for neighbour in np.argsort(angular_distance[index])[1 : selected_k + 1]:
            neighbours[index].add(int(neighbour))
            neighbours[int(neighbour)].add(index)
    tree = minimum_spanning_tree(angular_distance).tocoo()
    for first, second in zip(tree.row, tree.col, strict=True):
        neighbours[int(first)].add(int(second))
        neighbours[int(second)].add(int(first))
    weights = libpysal.weights.W(
        {index: sorted(values) for index, values in neighbours.items()}
    )
    if weights.n_components != 1:
        raise RuntimeError("Connected spatial weights construction failed")
    weights.transform = "R"

    trajectory_indexed = trajectories.set_index("country_code")
    ordered_codes = geography.index.astype(str).tolist()
    primary_indexed = primary.set_index("country_code")
    spatial = pd.DataFrame(index=ordered_codes)
    spatial["country_name"] = primary_indexed.loc[ordered_codes, "country_name"]
    spatial["under5_log_change"] = np.log(
        primary_indexed.loc[ordered_codes, "under5_2023"]
        / primary_indexed.loc[ordered_codes, "under5_1990"]
    )
    spatial["baseline_log_under5"] = np.log(
        primary_indexed.loc[ordered_codes, "under5_1990"]
    )
    spatial["co2_fitted_log_change"] = trajectory_indexed.loc[
        ordered_codes, "co2_fitted_log_change"
    ]
    spatial["energy_fitted_log_change"] = trajectory_indexed.loc[
        ordered_codes, "energy_fitted_log_change"
    ]

    spatial["longitude"] = lonlat.x.to_numpy()
    spatial["latitude"] = lonlat.y.to_numpy()
    spatial["country_code"] = spatial.index

    diagnostic_rows: list[dict[str, object]] = []
    np.random.seed(RANDOM_SEED)
    for variable in [
        "under5_log_change",
        "co2_fitted_log_change",
        "energy_fitted_log_change",
    ]:
        moran = esda.Moran(spatial[variable].to_numpy(float), weights, permutations=999)
        diagnostic_rows.append(
            {
                "variable": variable,
                "morans_i": float(moran.I),
                "expected_i": float(moran.EI),
                "permutation_p_value": float(moran.p_sim),
                "z_score": float(moran.z_sim),
                "weights": (
                    f"symmetric {selected_k}-nearest-neighbour plus minimum-spanning-tree "
                    "row-standardized Natural Earth representative points"
                ),
            }
        )

    y = spatial[["under5_log_change"]].to_numpy(float)
    predictors = [
        "baseline_log_under5",
        "co2_fitted_log_change",
        "energy_fitted_log_change",
    ]
    x_raw = spatial[predictors].to_numpy(float)
    x_mean = x_raw.mean(axis=0)
    x_sd = x_raw.std(axis=0, ddof=0)
    x = (x_raw - x_mean) / x_sd
    models = {
        "spatial_lag_ml": spreg.ML_Lag(
            y,
            x,
            w=weights,
            name_y="under5_log_change",
            name_x=predictors,
            method="ord",
        ),
        "spatial_error_ml": spreg.ML_Error(
            y,
            x,
            w=weights,
            name_y="under5_log_change",
            name_x=predictors,
            method="ord",
        ),
    }
    model_rows: list[dict[str, object]] = []
    residual_rows: list[dict[str, object]] = []
    for model_name, model in models.items():
        names = list(model.name_x)
        if model_name == "spatial_lag_ml":
            names.append("spatial_lag_under5_log_change")
        elif len(names) < len(model.betas):
            names.append("spatial_error_lambda")
        for index, name in enumerate(names):
            if index >= len(model.betas):
                continue
            model_rows.append(
                {
                    "model": model_name,
                    "term": name,
                    "estimate": float(model.betas[index, 0]),
                    "standard_error": float(model.std_err[index]),
                    "z_value": float(model.z_stat[index][0]),
                    "p_value": float(model.z_stat[index][1]),
                    "n_countries": int(model.n),
                    "log_likelihood": float(model.logll),
                    "aic": float(model.aic),
                    "schwarz_bic": float(model.schwarz),
                }
            )
        np.random.seed(RANDOM_SEED + 1)
        residuals = (
            np.asarray(model.e_filtered).ravel()
            if model_name == "spatial_error_ml"
            else np.asarray(model.u).ravel()
        )
        residual_moran = esda.Moran(residuals, weights, permutations=999)
        residual_rows.append(
            {
                "model": model_name,
                "residual_morans_i": float(residual_moran.I),
                "residual_permutation_p_value": float(residual_moran.p_sim),
            }
        )
    metadata = {
        "natural_earth_version": "5.1.1",
        "natural_earth_boundary_view": "de facto",
        "natural_earth_sha256": file_sha256(NATURAL_EARTH),
        "weights": (
            f"symmetric {selected_k}-nearest-neighbour plus minimum-spanning-tree "
            "great-circle graph on Natural Earth representative points; row standardized"
        ),
        "weights_components": int(weights.n_components),
        "interpretation_boundary": "Ecological spatial association only; spatial lag/error terms are not causal policy effects.",
        "residual_diagnostics": residual_rows,
    }
    return spatial.reset_index(drop=True), pd.DataFrame(diagnostic_rows), pd.DataFrame(model_rows), metadata


def build_country_audit_records(
    primary: pd.DataFrame,
    trajectories: pd.DataFrame,
    bootstrap: pd.DataFrame,
    benchmarks: pd.DataFrame,
    time_country: pd.DataFrame,
    kaya: pd.DataFrame,
    mixture: pd.DataFrame,
    spatial: pd.DataFrame,
) -> list[dict[str, object]]:
    trajectory_map = trajectories.set_index("country_code")
    bootstrap_map = bootstrap.set_index("country_code")
    benchmark_map = benchmarks.set_index("country_code")
    kaya_map = kaya.set_index("country_code")
    mixture_map = mixture.set_index("country_code")
    spatial_map = spatial.set_index("country_code")
    time_map = {
        code: group.set_index("window")["joint_state"].to_dict()
        for code, group in time_country.groupby("country_code")
    }
    source_definitions = [
        {
            "indicator_id": "SH.DYN.MORT",
            "source": "World Bank World Development Indicators",
            "unit": "deaths per 1,000 live births",
        },
        {
            "indicator_id": "EN.GHG.CO2.PC.CE.AR5",
            "source": "World Bank World Development Indicators",
            "unit": "t CO2e per capita excluding LULUCF",
        },
        {
            "indicator_id": "EG.USE.PCAP.KG.OE",
            "source": "World Bank World Development Indicators",
            "unit": "kg of oil equivalent per capita",
        },
    ]
    records: list[dict[str, object]] = []
    for row in primary.sort_values("country_code").itertuples():
        code = str(row.country_code)
        trajectory = trajectory_map.loc[code]
        boot = bootstrap_map.loc[code]
        benchmark = benchmark_map.loc[code]
        probabilities = {
            label: float(
                boot[
                    "prob_" + label.lower().replace(" ", "_").replace("|", "and")
                ]
            )
            for label in JOINT_STATE_ORDER
        }

        def trajectory_record(prefix: str) -> dict[str, object]:
            breakpoint = trajectory[f"{prefix}_breakpoint_year"]
            return {
                "state": trajectory[f"{prefix}_state"],
                "magnitude": trajectory[f"{prefix}_magnitude"],
                "shape": trajectory[f"{prefix}_shape"],
                "model": trajectory[f"{prefix}_model"],
                "breakpoint_year": int(breakpoint) if pd.notna(breakpoint) else None,
                "fitted_fraction_change": float(trajectory[f"{prefix}_fitted_fraction_change"]),
                "r_squared": float(trajectory[f"{prefix}_r_squared"]),
                "n_observations": int(trajectory[f"{prefix}_n_observations"]),
            }

        kaya_record = None
        if code in kaya_map.index:
            kaya_record = {
                key: float(kaya_map.loc[code, key])
                for key in [
                    "observed_co2_pc_change",
                    "affluence_contribution",
                    "energy_intensity_contribution",
                    "carbon_intensity_contribution",
                    "closure_error",
                ]
            }
            kaya_record["dominant_absolute_component"] = str(
                kaya_map.loc[code, "dominant_absolute_component"]
            )
        mixture_record = {
            "class": int(mixture_map.loc[code, "mixture_class"]),
            "max_probability": float(mixture_map.loc[code, "mixture_max_probability"]),
            "normalized_entropy": float(mixture_map.loc[code, "mixture_normalized_entropy"]),
        }
        spatial_record = {
            "longitude": float(spatial_map.loc[code, "longitude"]),
            "latitude": float(spatial_map.loc[code, "latitude"]),
        }
        records.append(
            {
                "schema_version": "advanced-country-audit-v1",
                "analysis_window": "1990-2023",
                "country_code": code,
                "country_name": str(row.country_name),
                "main_joint_state": str(trajectory["main_joint_state"]),
                "carbon": trajectory_record("co2"),
                "energy": trajectory_record("energy"),
                "bootstrap": {
                    "replicates": int(boot["bootstrap_replicates"]),
                    "block_length": int(boot["block_length"]),
                    "top_joint_state": str(boot["bootstrap_top_joint_state"]),
                    "top_probability": float(boot["bootstrap_top_probability"]),
                    "normalized_entropy": float(boot["bootstrap_normalized_entropy"]),
                    "joint_state_probabilities": probabilities,
                },
                "benchmarks": {
                    "endpoint": str(benchmark["endpoint"]),
                    "five_year_mean": str(benchmark["five_year_mean"]),
                    "theil_sen": str(benchmark["theil_sen"]),
                },
                "time_validation": time_map.get(code),
                "kaya": kaya_record,
                "mixture": mixture_record,
                "spatial": spatial_record,
                "sources": source_definitions,
            }
        )
    return records


def validate_and_write_records(records: list[dict[str, object]]) -> Path:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = []
    for record in records:
        record_errors = sorted(validator.iter_errors(record), key=lambda error: list(error.path))
        errors.extend((record["country_code"], error.message) for error in record_errors)
    if errors:
        raise RuntimeError(f"Country audit schema validation failed: {errors[:10]}")
    destination = ANALYSIS / "country_method_audit.jsonl"
    with destination.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return destination


def write_manifest(paths: list[Path], extra: dict[str, object]) -> None:
    import esda
    import geopandas
    import libpysal
    import sklearn
    import spreg
    import statsmodels

    manifest = {
        "analysis_window": "1990-2023",
        "primary_country_count": 138,
        "stable_fraction": DEFAULT_STABLE_FRACTION,
        "segmented_model": {
            "scale": "natural log",
            "maximum_breakpoints": 1,
            "minimum_segment_years": 8,
            "required_bic_improvement": 6.0,
        },
        "block_bootstrap": {
            "replicates": BOOTSTRAP_REPLICATES,
            "block_length": BOOTSTRAP_BLOCK_LENGTH,
            "resampling_unit": "paired carbon-energy residual blocks",
        },
        "simulation": {
            "replicates_per_scenario": SIMULATION_REPLICATES_PER_SCENARIO,
            "random_seed": RANDOM_SEED,
        },
        "claim_boundary": "Descriptive ecological screening; causal effects require a separate identified policy design.",
        "software": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
            "statsmodels": statsmodels.__version__,
            "geopandas": geopandas.__version__,
            "libpysal": libpysal.__version__,
            "esda": esda.__version__,
            "spreg": spreg.__version__,
        },
        "input_hashes": {
            str(path.relative_to(PROJECT)): file_sha256(path)
            for path in [OBSERVATIONS, METADATA, V12_COUNTRIES, NATURAL_EARTH, SCHEMA]
        },
        "output_hashes": {
            str(path.relative_to(PACKAGE)): file_sha256(path) for path in paths
        },
        **extra,
    }
    (ANALYSIS / "analysis_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main() -> None:
    for directory in [PACKAGE, ANALYSIS, FIGURES, TABLES]:
        directory.mkdir(parents=True, exist_ok=True)
    observations, metadata, primary = load_inputs()
    country_codes = primary.sort_values("country_code")["country_code"].tolist()
    wides = build_core_wides(observations, country_codes)

    trajectories, bootstrap, benchmarks = fit_country_trajectories(primary, wides)
    benchmark_agreement = method_agreement_table(
        benchmarks[["segmented", "endpoint", "five_year_mean", "theil_sen"]]
    )
    time_country, time_summary = time_validation(primary, wides, trajectories)
    simulation_raw, simulation_breakpoints, simulation_summary = simulation_recovery()
    kaya, kaya_summary = kaya_decomposition(primary, wides, trajectories)
    panel = build_panel(wides)
    fe_results, panel_diagnostics, gamm_summary, gamm_curves = fit_panel_models(panel)
    mixture, mixture_selection, mixture_summary, mixture_profiles = mixture_analysis(
        wides, trajectories
    )
    spatial, spatial_diagnostics, spatial_models, spatial_metadata = spatial_analysis(
        primary, trajectories
    )

    output_paths = [
        write_csv(trajectories, "trajectory_audit.csv"),
        write_csv(bootstrap, "bootstrap_membership.csv"),
        write_csv(benchmarks, "benchmark_classifications.csv"),
        write_csv(benchmark_agreement, "benchmark_agreement.csv"),
        write_csv(time_country, "time_validation_country.csv"),
        write_csv(time_summary, "time_validation_summary.csv"),
        write_csv(simulation_raw, "simulation_classifications.csv"),
        write_csv(simulation_breakpoints, "simulation_breakpoint_recovery.csv"),
        write_csv(simulation_summary, "simulation_recovery_summary.csv"),
        write_csv(kaya, "kaya_lmdi_country.csv"),
        write_csv(kaya_summary, "kaya_lmdi_summary.csv"),
        write_csv(panel, "annual_panel_analysis.csv"),
        write_csv(fe_results, "panel_fixed_effects_results.csv"),
        write_csv(panel_diagnostics, "panel_model_diagnostics.csv"),
        write_csv(gamm_curves, "gamm_partial_curves.csv"),
        write_csv(mixture, "trajectory_mixture_assignments.csv"),
        write_csv(mixture_selection, "trajectory_mixture_selection.csv"),
        write_csv(mixture_profiles, "trajectory_mixture_profiles.csv"),
        write_csv(spatial, "spatial_country_coordinates.csv"),
        write_csv(spatial_diagnostics, "spatial_diagnostics.csv"),
        write_csv(spatial_models, "spatial_model_results.csv"),
    ]
    gamm_path = ANALYSIS / "gamm_summary.json"
    gamm_path.write_text(json.dumps(gamm_summary, indent=2) + "\n", encoding="utf-8")
    mixture_path = ANALYSIS / "trajectory_mixture_summary.json"
    mixture_path.write_text(json.dumps(mixture_summary, indent=2) + "\n", encoding="utf-8")
    spatial_path = ANALYSIS / "spatial_model_metadata.json"
    spatial_path.write_text(json.dumps(spatial_metadata, indent=2) + "\n", encoding="utf-8")
    output_paths.extend([gamm_path, mixture_path, spatial_path])

    records = build_country_audit_records(
        primary,
        trajectories,
        bootstrap,
        benchmarks,
        time_country,
        kaya,
        mixture,
        spatial,
    )
    audit_path = validate_and_write_records(records)
    output_paths.append(audit_path)

    extra = {
        "primary_joint_state_counts": trajectories["main_joint_state"].value_counts().to_dict(),
        "segmented_carbon_n": int((trajectories["co2_model"] == "segmented").sum()),
        "segmented_energy_n": int((trajectories["energy_model"] == "segmented").sum()),
        "bootstrap_primary_top_agreement_percent": float(
            (bootstrap["main_joint_state"] == bootstrap["bootstrap_top_joint_state"]).mean() * 100
        ),
        "kaya_country_count": int(len(kaya)),
        "mixture": mixture_summary,
        "gamm": gamm_summary,
        "spatial": spatial_metadata,
    }
    write_manifest(output_paths, extra)
    print(
        json.dumps(
            {
                "status": "PASS",
                "countries": len(trajectories),
                "joint_state_counts": trajectories["main_joint_state"].value_counts().to_dict(),
                "outputs": len(output_paths) + 1,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

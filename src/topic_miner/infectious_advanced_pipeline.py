from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from topic_miner.config import load_yaml
from topic_miner.infectious_advanced import (
    add_service_composites,
    classify_sequence,
    detect_takeoff_year,
    label_stability_consensus,
    temporal_replication_status,
)
from topic_miner.infectious_policy import assess_policy_claim, fit_synthetic_control
from topic_miner.infectious_screen import summarize_trajectories
from topic_miner.io import write_csv, write_json
from topic_miner.sources.worldbank import WorldBankClient, WorldBankError


BASE_PANEL_PATH = Path("data/processed/infectious_screen/country_year_panel.csv")
BASE_MANIFEST_PATH = Path("reports/infectious_screen/run_manifest.json")
PROCESSED_DIR = Path("data/processed/infectious_advanced")
RAW_DIR = Path("data/raw/infectious_advanced/worldbank")
REPORT_DIR = Path("reports/infectious_advanced")
FIGURE_DIR = REPORT_DIR / "figures"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_frame(path: Path, frame: pd.DataFrame, start_year: int, end_year: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = frame.copy()
    if "requested_start_year" not in out:
        out["requested_start_year"] = int(start_year)
    if "requested_end_year" not in out:
        out["requested_end_year"] = int(end_year)
    write_csv(path, out)


def _fetch_context(config: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, list[dict[str, Any]], pd.DataFrame]:
    client = WorldBankClient(timeout=90)
    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])
    frames: list[pd.DataFrame] = []
    statuses: list[dict[str, Any]] = []
    for spec in config["additional_worldbank_indicators"]:
        cache = RAW_DIR / f"indicator_{spec['id'].replace('.', '_')}.json"
        try:
            # Preserve aggregate observations in the normalized acquisition layer;
            # the country panel merge performs the analysis-only filtering later.
            frame = client.fetch_indicator(spec, RAW_DIR, countries_only=False, use_cache=cache.exists())
            frames.append(frame)
            statuses.append(
                {
                    "source": "World Bank API",
                    "indicator_id": spec["id"],
                    "status": "success" if len(frame) else "empty",
                    "rows": int(len(frame)),
                    "analysis_window_country_count": int(
                        frame.loc[frame["year"].between(start_year, end_year), "country_code"].nunique()
                    ) if len(frame) else 0,
                    "year_min": int(frame["year"].min()) if len(frame) else None,
                    "year_max": int(frame["year"].max()) if len(frame) else None,
                    "raw_path": str(cache),
                    "raw_sha256": _sha256(cache) if cache.exists() else None,
                }
            )
        except (WorldBankError, OSError, ValueError) as exc:
            statuses.append(
                {
                    "source": "World Bank API",
                    "indicator_id": spec["id"],
                    "status": "blocked_by_source_or_network",
                    "rows": 0,
                    "detail": str(exc),
                }
            )
    context = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not context.empty:
        key_map = {item["id"]: item["key"] for item in config["additional_worldbank_indicators"]}
        context["metric"] = context["indicator_id"].map(key_map)
        wide = context.pivot_table(
            index=["country_code", "year"], columns="metric", values="value", aggfunc="mean"
        ).reset_index()
    else:
        wide = pd.DataFrame(columns=["country_code", "year"])
    try:
        metadata = client.fetch_countries(RAW_DIR, use_cache=(RAW_DIR / "countries.json").exists())
        metadata = metadata[metadata["region_id"].ne("NA")].copy()
        countries_path = RAW_DIR / "countries.json"
        statuses.append(
            {
                "source": "World Bank country metadata",
                "indicator_id": "COUNTRY_METADATA",
                "status": "success",
                "rows": int(len(metadata)),
                "analysis_window_country_count": int(len(metadata)),
                "raw_path": str(countries_path),
                "raw_sha256": _sha256(countries_path) if countries_path.exists() else None,
            }
        )
    except (WorldBankError, OSError, ValueError) as exc:
        metadata = pd.DataFrame(columns=["country_code", "region_name", "income_level"])
        statuses.append({"source": "World Bank country metadata", "status": "blocked", "detail": str(exc)})
    return wide, metadata, statuses, context


def _screen_config(base: dict[str, Any], advanced: dict[str, Any], window: dict[str, Any], threshold: float) -> dict[str, Any]:
    cfg = json.loads(json.dumps(base))
    cfg["analysis"].update(
        {
            "start_year": int(advanced["analysis"]["start_year"]),
            "end_year": int(advanced["analysis"]["end_year"]),
            "start_window": list(window["start"]),
            "end_window": list(window["end"]),
            "min_years_per_core_metric": int(advanced["analysis"]["min_years_per_metric"]),
            "min_endpoint_span_years": int(advanced["analysis"]["min_endpoint_span_years"]),
            "robust_z_threshold": float(threshold),
        }
    )
    return cfg


def _run_specifications(panel: pd.DataFrame, base: dict[str, Any], advanced: dict[str, Any]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    wash_versions = {
        "safely_managed": ["safely_managed_drinking_water", "safely_managed_sanitation"],
        "at_least_basic": ["basic_drinking_water", "basic_sanitation"],
    }
    energy = ["clean_cooking_access", "electricity_access"]
    for wash_version, wash_columns in wash_versions.items():
        if not set(wash_columns).issubset(panel.columns):
            continue
        for mode in advanced["analysis"]["composite_modes"]:
            composite = add_service_composites(panel, wash_columns, energy, mode).rename(
                columns={
                    "wash_access": "wash_access_original",
                    "household_energy_access": "household_energy_access_original",
                    "wash_access_spec": "wash_access",
                    "household_energy_access_spec": "household_energy_access",
                }
            )
            for window in advanced["analysis"]["endpoint_windows"]:
                for threshold in advanced["analysis"]["thresholds"]:
                    cfg = _screen_config(base, advanced, window, float(threshold))
                    summary = summarize_trajectories(composite, cfg)
                    if summary.empty:
                        continue
                    summary = summary.rename(columns={"screen_label": "label"})
                    summary["wash_version"] = wash_version
                    summary["composite_mode"] = mode
                    summary["endpoint_window_id"] = window["id"]
                    summary["threshold"] = float(threshold)
                    summary["is_primary_spec"] = (
                        (wash_version == "safely_managed")
                        & (mode == "arithmetic")
                        & (window["id"] == "full")
                        & np.isclose(float(threshold), advanced["analysis"]["primary_threshold"])
                    )
                    frames.append(summary)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _temporal_holdout(panel: pd.DataFrame, base: dict[str, Any], advanced: dict[str, Any]) -> pd.DataFrame:
    temporal = advanced["analysis"]["temporal_holdout"]
    width = int(temporal["endpoint_width"])
    results = []
    for period, (start, end) in [("discovery", temporal["discovery"]), ("validation", temporal["validation"])]:
        cfg = json.loads(json.dumps(base))
        cfg["analysis"].update(
            {
                "start_year": int(start),
                "end_year": int(end),
                "start_window": [int(start), int(start) + width - 1],
                "end_window": [int(end) - width + 1, int(end)],
                "min_years_per_core_metric": 6,
                "min_endpoint_span_years": 5,
                "robust_z_threshold": float(advanced["analysis"]["primary_threshold"]),
            }
        )
        summary = summarize_trajectories(panel[panel["year"].between(start, end)], cfg)
        results.append(summary[["country_code", "cause_code", "screen_label", "screen_eligible"]].rename(
            columns={"screen_label": f"{period}_label", "screen_eligible": f"{period}_eligible"}
        ))
    merged = results[0].merge(results[1], on=["country_code", "cause_code"], how="outer")
    statuses = []
    for _, row in merged.iterrows():
        discovery_eligible = bool(row.get("discovery_eligible", False)) if pd.notna(row.get("discovery_eligible")) else False
        validation_eligible = bool(row.get("validation_eligible", False)) if pd.notna(row.get("validation_eligible")) else False
        if not discovery_eligible and not validation_eligible:
            status = "BLOCKED_BOTH_PERIODS_COVERAGE"
        elif not discovery_eligible:
            status = "BLOCKED_DISCOVERY_COVERAGE"
        elif not validation_eligible:
            status = "BLOCKED_VALIDATION_COVERAGE"
        else:
            status = temporal_replication_status(str(row["discovery_label"]), str(row["validation_label"]))
        statuses.append(status)
    merged["temporal_replication_status"] = statuses
    merged["discovery_window"] = f"{temporal['discovery'][0]}-{temporal['discovery'][1]}"
    merged["validation_window"] = f"{temporal['validation'][0]}-{temporal['validation'][1]}"
    return merged


def _transition_sequences(panel: pd.DataFrame, advanced: dict[str, Any]) -> pd.DataFrame:
    exposure = panel.drop_duplicates(["country_code", "year"]).copy()
    settings = advanced["analysis"]["transition"]
    rows = []
    for country_code, group in exposure.groupby("country_code"):
        group = group.set_index("year").sort_index()
        wash_start = group.loc[group.index <= 2002, "wash_access"].median()
        energy_start = group.loc[group.index <= 2002, "household_energy_access"].median()
        for gain in settings["gain_thresholds"]:
            for rolling in settings["rolling_windows"]:
                wash_year = detect_takeoff_year(group["wash_access"], float(gain), int(rolling))
                energy_year = detect_takeoff_year(group["household_energy_access"], float(gain), int(rolling))
                rows.append(
                    {
                        "country_code": country_code,
                        "gain_threshold_pp": float(gain),
                        "rolling_years": int(rolling),
                        "wash_takeoff_year": wash_year,
                        "energy_takeoff_year": energy_year,
                        "wash_start": wash_start,
                        "energy_start": energy_start,
                        "sequence_type": classify_sequence(
                            wash_year,
                            energy_year,
                            None if pd.isna(wash_start) else float(wash_start),
                            None if pd.isna(energy_start) else float(energy_start),
                            int(settings["synchrony_years"]),
                            float(settings["already_high_threshold"]),
                        ),
                    }
                )
    raw = pd.DataFrame(rows)
    consensus = []
    for country_code, group in raw.groupby("country_code"):
        counts = group["sequence_type"].value_counts()
        modal = str(counts.index[0])
        consensus.append(
            {
                "country_code": country_code,
                "modal_sequence_type": modal,
                "sequence_support": float(counts.iloc[0] / len(group)),
                "sequence_specifications": int(len(group)),
                "sequence_stable": bool(counts.iloc[0] / len(group) >= 0.75),
                "sequence_types_observed": int(counts.size),
            }
        )
    return raw.merge(pd.DataFrame(consensus), on="country_code", how="left")


def _country_context(panel: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    context_columns = [
        "gdp_per_capita_ppp_constant",
        "urban_population_percent",
        "dpt_immunization",
        "measles_immunization",
        "fertility_rate",
        "health_spending_gdp_percent",
        "female_secondary_enrollment_lagged",
    ]
    rows = []
    unique = panel.drop_duplicates(["country_code", "year"])
    for country_code, group in unique.groupby("country_code"):
        row: dict[str, Any] = {"country_code": country_code}
        for column in context_columns:
            if column not in group:
                row[f"{column}_baseline"] = np.nan
                continue
            row[f"{column}_baseline"] = group.loc[group["year"].between(2000, 2004), column].median()
        rows.append(row)
    return pd.DataFrame(rows).merge(
        metadata[["country_code", "region_name", "income_level"]], on="country_code", how="left"
    )


def _peer_benchmark(primary: pd.DataFrame, context: pd.DataFrame, advanced: dict[str, Any]) -> pd.DataFrame:
    eligible = primary[primary["screen_eligible"].fillna(False)].copy().merge(context, on="country_code", how="left")
    eligible["baseline_log_mortality"] = np.log1p(eligible["under5_death_rate_per_100k_start"])
    target = "under5_death_rate_per_100k_annual_change"
    numeric = [
        "baseline_log_mortality",
        "gdp_per_capita_ppp_constant_baseline",
        "urban_population_percent_baseline",
        "dpt_immunization_baseline",
        "measles_immunization_baseline",
        "fertility_rate_baseline",
        "health_spending_gdp_percent_baseline",
        "female_secondary_enrollment_lagged_baseline",
    ]
    categorical = ["region_name", "income_level"]
    frames = []
    for cause_code, group in eligible.groupby("cause_code"):
        group = group.copy().reset_index(drop=True)
        folds = min(int(advanced["analysis"]["peer_benchmark"]["folds"]), len(group))
        preprocessor = ColumnTransformer(
            [
                ("numeric", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
                ("categorical", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
            ]
        )
        model = Pipeline(
            [
                ("preprocess", preprocessor),
                ("ridge", RidgeCV(alphas=advanced["analysis"]["peer_benchmark"]["ridge_alphas"])),
            ]
        )
        splitter = KFold(n_splits=folds, shuffle=True, random_state=int(advanced["analysis"]["peer_benchmark"]["random_seed"]))
        predicted = cross_val_predict(model, group[numeric + categorical], group[target], cv=splitter)
        group["peer_expected_mortality_improvement"] = predicted
        group["peer_residual"] = group[target] - predicted
        scale = float(group["peer_residual"].std(ddof=0))
        group["peer_residual_z"] = group["peer_residual"] / scale if scale > 0 else 0.0
        group["peer_benchmark_status"] = np.where(
            group["peer_residual_z"] <= -1.0, "WORSE_THAN_CONTEXT_PEERS",
            np.where(group["peer_residual_z"] >= 1.0, "BETTER_THAN_CONTEXT_PEERS", "WITHIN_PEER_RANGE"),
        )
        group["peer_model"] = "out_of_fold_ridge_without_wash_or_energy"
        group["peer_folds"] = folds
        frames.append(group)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _selection_audit(primary: pd.DataFrame, context: pd.DataFrame, advanced: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    data = primary.merge(context, on="country_code", how="left").copy()
    data["included"] = data["screen_eligible"].fillna(False).astype(int)
    numeric = [
        "under5_death_rate_per_100k_start",
        "gdp_per_capita_ppp_constant_baseline",
        "urban_population_percent_baseline",
        "dpt_immunization_baseline",
        "measles_immunization_baseline",
        "fertility_rate_baseline",
        "health_spending_gdp_percent_baseline",
    ]
    rows = []
    for cause_code, group in data.groupby("cause_code"):
        for column in numeric:
            included = pd.to_numeric(group.loc[group["included"].eq(1), column], errors="coerce")
            excluded = pd.to_numeric(group.loc[group["included"].eq(0), column], errors="coerce")
            pooled = np.sqrt((included.var(ddof=1) + excluded.var(ddof=1)) / 2)
            smd = (included.mean() - excluded.mean()) / pooled if pd.notna(pooled) and pooled > 0 else np.nan
            rows.append(
                {
                    "cause_code": cause_code,
                    "variable": column,
                    "included_n": int(included.notna().sum()),
                    "excluded_n": int(excluded.notna().sum()),
                    "included_mean": included.mean(),
                    "excluded_mean": excluded.mean(),
                    "standardized_mean_difference": smd,
                    "material_imbalance": bool(pd.notna(smd) and abs(smd) >= 0.20),
                }
            )
        for column in ["region_name", "income_level"]:
            levels = sorted(group[column].dropna().astype(str).unique())
            for level in levels:
                included_binary = group.loc[group["included"].eq(1), column].astype(str).eq(level).astype(float)
                excluded_binary = group.loc[group["included"].eq(0), column].astype(str).eq(level).astype(float)
                included_mean, excluded_mean = included_binary.mean(), excluded_binary.mean()
                pooled_probability = (included_mean + excluded_mean) / 2
                pooled_sd = np.sqrt(pooled_probability * (1 - pooled_probability))
                smd = (included_mean - excluded_mean) / pooled_sd if pooled_sd > 0 else np.nan
                rows.append(
                    {
                        "cause_code": cause_code,
                        "variable": f"{column}:{level}",
                        "included_n": int(len(included_binary)),
                        "excluded_n": int(len(excluded_binary)),
                        "included_mean": included_mean,
                        "excluded_mean": excluded_mean,
                        "standardized_mean_difference": smd,
                        "material_imbalance": bool(pd.notna(smd) and abs(smd) >= 0.20),
                    }
                )
    propensity_frames = []
    categorical = ["region_name", "income_level"]
    for cause_code, group in data.groupby("cause_code"):
        group = group.copy().reset_index(drop=True)
        preprocess = ColumnTransformer(
            [
                ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
                ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
            ]
        )
        model = Pipeline([("preprocess", preprocess), ("model", LogisticRegression(max_iter=2000, class_weight="balanced"))])
        model.fit(group[numeric + categorical], group["included"])
        group["inclusion_propensity"] = model.predict_proba(group[numeric + categorical])[:, 1]
        group["ipw"] = np.where(group["included"].eq(1), 1.0 / group["inclusion_propensity"], np.nan)
        overlap_ok = bool(group["inclusion_propensity"].between(0.05, 0.95).mean() >= 0.90 and group["ipw"].max() <= 20)
        group["ipw_status"] = "PASS_OVERLAP" if overlap_ok else "BLOCKED_IPW_POOR_OVERLAP"
        propensity_frames.append(group[["country_code", "cause_code", "included", "inclusion_propensity", "ipw", "ipw_status"]])
    return pd.DataFrame(rows), pd.concat(propensity_frames, ignore_index=True)


def _sequence_outcomes(sequences: pd.DataFrame, primary: pd.DataFrame, seed: int = 20260719) -> pd.DataFrame:
    consensus = sequences.drop_duplicates("country_code")[["country_code", "modal_sequence_type", "sequence_support", "sequence_stable"]]
    data = primary[primary["screen_eligible"].fillna(False)].merge(consensus, on="country_code", how="left")
    rng = np.random.default_rng(seed)
    rows = []
    for (cause_code, sequence), group in data.groupby(["cause_code", "modal_sequence_type"]):
        values = group["under5_death_rate_per_100k_annual_change"].dropna().to_numpy()
        boot = np.array([rng.choice(values, len(values), replace=True).mean() for _ in range(1000)]) if len(values) else np.array([])
        rows.append(
            {
                "cause_code": cause_code,
                "modal_sequence_type": sequence,
                "countries": int(len(values)),
                "mean_annual_log_mortality_improvement": float(values.mean()) if len(values) else np.nan,
                "bootstrap_ci_low": float(np.quantile(boot, 0.025)) if len(boot) else np.nan,
                "bootstrap_ci_high": float(np.quantile(boot, 0.975)) if len(boot) else np.nan,
                "claim_boundary": "Descriptive country-group contrast; not a sequence effect.",
            }
        )
    return pd.DataFrame(rows)


def _ipw_signal_sensitivity(primary: pd.DataFrame, propensity: pd.DataFrame) -> pd.DataFrame:
    data = primary.merge(
        propensity[["country_code", "cause_code", "included", "ipw", "ipw_status"]],
        on=["country_code", "cause_code"],
        how="left",
    )
    data = data[data["screen_eligible"].fillna(False)].copy()
    rows = []
    for (cause_code, label), group in data.groupby(["cause_code", "label"]):
        weights = pd.to_numeric(group["ipw"], errors="coerce")
        all_cause = data[data["cause_code"].eq(cause_code)]
        all_weights = pd.to_numeric(all_cause["ipw"], errors="coerce")
        ipw_status = str(group["ipw_status"].iloc[0])
        weighted_fraction = (
            float(weights.sum() / all_weights.sum())
            if ipw_status == "PASS_OVERLAP" and all_weights.sum() > 0
            else np.nan
        )
        rows.append(
            {
                "cause_code": cause_code,
                "label": label,
                "country_count": int(len(group)),
                "unweighted_fraction": float(len(group) / len(all_cause)),
                "ipw_weighted_fraction": weighted_fraction,
                "ipw_status": ipw_status,
                "claim_boundary": "Missingness sensitivity among observed countries; not population correction or causal weighting.",
            }
        )
    return pd.DataFrame(rows)


def _policy_source_status(events: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for event in events:
        try:
            response = requests.get(event["source_url"], timeout=30, stream=True)
            status = "accessible" if response.status_code < 400 else "http_error"
            http_status = response.status_code
            response.close()
        except requests.RequestException as exc:
            status, http_status = "network_error", None
            rows.append({**event, "source_access_status": status, "http_status": http_status, "detail": str(exc)})
            continue
        rows.append({**event, "source_access_status": status, "http_status": http_status, "detail": ""})
    return pd.DataFrame(rows)


def _policy_events(
    panel: pd.DataFrame,
    metadata: pd.DataFrame,
    advanced: dict[str, Any],
    source_registry: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    settings = advanced["analysis"]["policy"]
    results, paths, placebo_rows = [], [], []
    region_map = metadata.set_index("country_code")["region_name"].to_dict() if len(metadata) else {}
    source_access = source_registry.set_index("id")["source_access_status"].to_dict() if len(source_registry) else {}
    for event in advanced["policy_events"]:
        event_id = event["id"]
        year = int(event["event_year"])
        cause = int(event["primary_cause_code"])
        outcome = panel[panel["cause_code"].eq(cause)].copy()
        pre_years = list(range(year - int(settings["pre_years"]), year))
        allowed_end = min(year + int(settings["post_years"]) - 1, 2019)
        post_years = list(range(year, allowed_end + 1))
        needed_years = pre_years + post_years
        outcome_wide = outcome.pivot_table(index="year", columns="country_code", values="under5_death_rate_per_100k", aggfunc="mean")
        exposure_wide = outcome.drop_duplicates(["country_code", "year"]).pivot_table(
            index="year", columns="country_code", values=event["exposure"], aggfunc="mean"
        )
        treated = event["country_code"]
        if source_access.get(event_id) != "accessible":
            results.append(
                {
                    **event,
                    "claim_status": "BLOCKED_POLICY_SOURCE_PROVENANCE",
                    "donor_count": 0,
                    "detail": "Policy timing source was not accessible; estimation was not attempted.",
                }
            )
            continue
        status_override = None
        if len(post_years) < int(settings["post_years"]):
            status_override = "BLOCKED_SHORT_COVID_FREE_POST_PERIOD"
        if treated not in outcome_wide or treated not in exposure_wide or not set(needed_years).issubset(outcome_wide.index):
            results.append({**event, "claim_status": "BLOCKED_DATA", "donor_count": 0, "detail": "treated outcome/exposure years incomplete"})
            continue
        complete_outcome = outcome_wide.reindex(needed_years).notna().all()
        complete_exposure = exposure_wide.reindex(needed_years).notna().all()
        donors = [c for c in outcome_wide.columns if c != treated and complete_outcome.get(c, False) and complete_exposure.get(c, False)]
        treated_region = region_map.get(treated)
        same_region = [c for c in donors if region_map.get(c) == treated_region]
        if len(same_region) >= int(settings["min_donors"]):
            donors = same_region
            donor_scope = "same_world_bank_region"
        else:
            donor_scope = "global_complete_case"
        if len(donors) < int(settings["min_donors"]):
            results.append({**event, "claim_status": "BLOCKED_DONOR_COUNT", "donor_count": len(donors), "donor_scope": donor_scope, "detail": "too few complete donors"})
            continue
        y_pre = np.log1p(outcome_wide.loc[pre_years, treated].to_numpy())
        donor_pre = np.log1p(outcome_wide.loc[pre_years, donors].to_numpy())
        x_pre = exposure_wide.loc[pre_years, treated].to_numpy(dtype=float)
        donor_x_pre = exposure_wide.loc[pre_years, donors].to_numpy(dtype=float)
        # Balance pretreatment outcome and the infrastructure exposure itself.
        def standardize_rows(target: np.ndarray, donor_matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            centers = np.nanmean(donor_matrix, axis=1)
            scales = np.nanstd(donor_matrix, axis=1)
            scales = np.where(scales > 1e-8, scales, 1.0)
            return (target - centers) / scales, (donor_matrix - centers[:, None]) / scales[:, None]

        y_scaled, donor_y_scaled = standardize_rows(y_pre, donor_pre)
        x_scaled, donor_x_scaled = standardize_rows(x_pre, donor_x_pre)
        fit = fit_synthetic_control(
            np.concatenate([y_scaled, x_scaled]),
            np.vstack([donor_y_scaled, donor_x_scaled]),
        )
        synthetic_outcome = np.log1p(outcome_wide.loc[needed_years, donors].to_numpy()) @ fit["weights"]
        treated_outcome = np.log1p(outcome_wide.loc[needed_years, treated].to_numpy())
        synthetic_exposure = exposure_wide.loc[needed_years, donors].to_numpy() @ fit["weights"]
        treated_exposure = exposure_wide.loc[needed_years, treated].to_numpy()
        post_slice = slice(len(pre_years), len(needed_years))
        post_gap = float(np.mean(treated_outcome[post_slice] - synthetic_outcome[post_slice]))
        first_stage = float(np.mean(treated_exposure[post_slice] - synthetic_exposure[post_slice]))
        pre_scale = float(np.std(y_pre, ddof=0))
        raw_pre_rmspe = float(np.sqrt(np.mean(np.square(y_pre - donor_pre @ fit["weights"]))))
        pre_ratio = float(raw_pre_rmspe / pre_scale) if pre_scale > 0 else np.inf
        exposure_pre_rmspe = float(np.sqrt(np.mean(np.square(x_pre - donor_x_pre @ fit["weights"]))))
        placebo_statistics = []
        placebo_pool = donors
        for placebo in placebo_pool:
            placebo_donors = [c for c in donors if c != placebo]
            placebo_target = np.log1p(outcome_wide.loc[pre_years, placebo].to_numpy())
            placebo_donor_y = np.log1p(outcome_wide.loc[pre_years, placebo_donors].to_numpy())
            placebo_x = exposure_wide.loc[pre_years, placebo].to_numpy(dtype=float)
            placebo_donor_x = exposure_wide.loc[pre_years, placebo_donors].to_numpy(dtype=float)
            placebo_y_scaled, placebo_donor_y_scaled = standardize_rows(placebo_target, placebo_donor_y)
            placebo_x_scaled, placebo_donor_x_scaled = standardize_rows(placebo_x, placebo_donor_x)
            try:
                placebo_fit = fit_synthetic_control(
                    np.concatenate([placebo_y_scaled, placebo_x_scaled]),
                    np.vstack([placebo_donor_y_scaled, placebo_donor_x_scaled]),
                    max_iter=5000,
                )
            except ValueError:
                continue
            placebo_synth = np.log1p(outcome_wide.loc[post_years, placebo_donors].to_numpy()) @ placebo_fit["weights"]
            placebo_gap = float(np.mean(np.log1p(outcome_wide.loc[post_years, placebo].to_numpy()) - placebo_synth))
            placebo_raw_rmspe = float(np.sqrt(np.mean(np.square(placebo_target - placebo_donor_y @ placebo_fit["weights"]))))
            placebo_statistic = placebo_gap / max(placebo_raw_rmspe, 1e-8)
            prefit_eligible = placebo_raw_rmspe <= float(settings["max_placebo_pre_rmspe_multiple"]) * max(raw_pre_rmspe, 1e-8)
            if prefit_eligible:
                placebo_statistics.append(placebo_statistic)
            placebo_rows.append(
                {
                    "event_id": event_id,
                    "placebo_country_code": placebo,
                    "post_log_gap": placebo_gap,
                    "pre_rmspe": placebo_raw_rmspe,
                    "post_gap_over_pre_rmspe": placebo_statistic,
                    "prefit_eligible": prefit_eligible,
                }
            )
        treated_statistic = post_gap / max(raw_pre_rmspe, 1e-8)
        placebo_p = float(
            (1 + sum(statistic <= treated_statistic for statistic in placebo_statistics))
            / (1 + len(placebo_statistics))
        ) if placebo_statistics else np.nan
        claim = assess_policy_claim(
            len(donors), pre_ratio, first_stage, placebo_p, post_gap,
            min_donors=int(settings["min_donors"]),
            max_pre_rmspe_ratio=float(settings["max_pre_rmspe_ratio"]),
            min_exposure_first_stage_pp=float(settings["min_exposure_first_stage_pp"]),
            placebo_p_threshold=float(settings["placebo_p_threshold"]),
        )
        if status_override is not None:
            claim = status_override
        results.append(
            {
                **event,
                "claim_status": claim,
                "donor_count": len(donors),
                "donor_scope": donor_scope,
                "pre_years": f"{pre_years[0]}-{pre_years[-1]}",
                "post_years": f"{post_years[0]}-{post_years[-1]}",
                "pre_rmspe": raw_pre_rmspe,
                "pre_rmspe_ratio": pre_ratio,
                "pre_exposure_rmspe_pp": exposure_pre_rmspe,
                "exposure_first_stage_pp": first_stage,
                "mean_post_log_mortality_gap": post_gap,
                "post_gap_over_pre_rmspe": treated_statistic,
                "placebo_p_one_sided": placebo_p,
                "placebo_count": len(placebo_pool),
                "placebo_prefit_eligible_count": len(placebo_statistics),
                "nonzero_donor_weights": int((fit["weights"] > 1e-4).sum()),
                "detail": "Associational national event pattern only; no causal policy-effect interpretation.",
            }
        )
        for idx, observed_year in enumerate(needed_years):
            paths.append(
                {
                    "event_id": event_id,
                    "country_code": treated,
                    "year": observed_year,
                    "period": "pre" if observed_year < year else "post",
                    "treated_log_mortality": treated_outcome[idx],
                    "synthetic_log_mortality": synthetic_outcome[idx],
                    "mortality_gap": treated_outcome[idx] - synthetic_outcome[idx],
                    "treated_exposure": treated_exposure[idx],
                    "synthetic_exposure": synthetic_exposure[idx],
                }
            )
    return pd.DataFrame(results), pd.DataFrame(paths), pd.DataFrame(placebo_rows)


def _make_figures(stability: pd.DataFrame, peer: pd.DataFrame, sequences: pd.DataFrame, policies: pd.DataFrame, policy_paths: pd.DataFrame) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    fig, ax = plt.subplots(figsize=(8, 4.8))
    counts = stability["stability_status"].value_counts()
    status_labels = {
        "NO_PRIMARY_MISMATCH": "No primary mismatch",
        "MEASUREMENT_OR_THRESHOLD_SENSITIVE": "Sensitive mismatch",
        "STABLE_MISMATCH_CORE": "Stable mismatch core",
    }
    labels = [status_labels.get(item, item) for item in counts.index]
    bars = ax.bar(labels, counts.values, color=["#8da0cb", "#fc8d62", "#66c2a5"][:len(counts)])
    ax.bar_label(bars, padding=3)
    ax.set_ylabel("country–cause rows")
    ax.set_title("Stability status across 36 specifications")
    ax.tick_params(axis="x", rotation=10)
    fig.tight_layout()
    path = FIGURE_DIR / "figure1_stability_status.png"; fig.savefig(path, dpi=180); plt.close(fig); paths.append(str(path))

    fig, ax = plt.subplots(figsize=(7, 5))
    for cause, group in peer.groupby("cause_name"):
        ax.scatter(group["peer_expected_mortality_improvement"], group["under5_death_rate_per_100k_annual_change"], s=20, alpha=.65, label=cause)
    limits = ax.get_xlim(); ax.plot(limits, limits, "--", color="black", linewidth=1)
    ax.set_xlabel("out-of-fold peer-expected improvement"); ax.set_ylabel("observed improvement"); ax.legend(fontsize=8)
    ax.set_title("Observed versus contextual peer-expected mortality improvement")
    fig.tight_layout(); path = FIGURE_DIR / "figure2_peer_benchmark.png"; fig.savefig(path, dpi=180); plt.close(fig); paths.append(str(path))

    fig, ax = plt.subplots(figsize=(8, 4.8))
    seq = sequences.drop_duplicates("country_code")["modal_sequence_type"].value_counts()
    sequence_labels = {
        "NO_DUAL_TAKEOFF": "No dual take-off",
        "ENERGY_ONLY": "Energy only",
        "ALREADY_HIGH_BOTH": "Already high in both",
        "WASH_ONLY": "WASH only",
        "WASH_FIRST": "WASH first",
        "ENERGY_FIRST": "Energy first",
        "SYNCHRONOUS": "Synchronous",
    }
    labels = [sequence_labels.get(item, item) for item in seq.index]
    bars = ax.bar(labels, seq.values, color="#5b9a6f"); ax.bar_label(bars, padding=3)
    ax.set_ylabel("countries"); ax.set_title("Modal infrastructure transition order")
    ax.tick_params(axis="x", rotation=15); fig.tight_layout(); path = FIGURE_DIR / "figure3_transition_order.png"; fig.savefig(path, dpi=180); plt.close(fig); paths.append(str(path))

    if not policy_paths.empty:
        events = list(policy_paths["event_id"].unique())
        claim_by_event = policies.set_index("id")["claim_status"].to_dict()
        fig, axes = plt.subplots(len(events), 1, figsize=(8, max(3, 2.6 * len(events))), squeeze=False)
        for ax, event in zip(axes[:, 0], events):
            group = policy_paths[policy_paths["event_id"].eq(event)]
            ax.plot(group["year"], group["treated_log_mortality"], marker="o", label="treated")
            ax.plot(group["year"], group["synthetic_log_mortality"], marker="o", label="synthetic")
            event_year = int(group.loc[group["period"].eq("post"), "year"].min())
            ax.axvline(event_year, linestyle="--", color="black", linewidth=1)
            ax.set_title(f"{event} — {claim_by_event.get(event, 'UNKNOWN')}", fontsize=10)
            ax.set_ylabel("log(rate + 1)"); ax.legend(fontsize=7)
        axes[-1, 0].set_xlabel("year")
        fig.tight_layout(); path = FIGURE_DIR / "figure4_policy_event_paths.png"; fig.savefig(path, dpi=180); plt.close(fig); paths.append(str(path))
    return paths


def _write_reports(manifest: dict[str, Any], stability: pd.DataFrame, temporal: pd.DataFrame, sequences: pd.DataFrame, peer: pd.DataFrame, selection: pd.DataFrame, policies: pd.DataFrame) -> None:
    stable_n = int(stability["stable_core"].sum()) if len(stability) else 0
    sensitive_n = int(stability["stability_status"].eq("MEASUREMENT_OR_THRESHOLD_SENSITIVE").sum()) if len(stability) else 0
    persistent_n = int(temporal["temporal_replication_status"].eq("PERSISTENT").sum()) if len(temporal) else 0
    stable_sequence_n = int(sequences.drop_duplicates("country_code")["sequence_stable"].sum()) if len(sequences) else 0
    material_bias = int(selection["material_imbalance"].sum()) if len(selection) else 0
    policy_counts = policies["claim_status"].value_counts().to_dict() if len(policies) else {}
    stable_countries = sorted(stability.loc[stability["stable_core"], "country_name"].dropna().unique())
    stable_country_text = ", ".join(stable_countries) if stable_countries else "none"
    stable_country_count = len(stable_countries)
    sequence_counts = sequences.drop_duplicates("country_code")["modal_sequence_type"].value_counts().to_dict()
    supported_event_count = int(policies["claim_status"].eq("SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN").sum()) if len(policies) else 0
    suggestive_event_names = policies.loc[
        policies["claim_status"].eq("SUGGESTIVE_EVENT_PATTERN"), "policy"
    ].dropna().astype(str).tolist() if len(policies) else []
    suggestive_event_text = ", ".join(suggestive_event_names) if suggestive_event_names else "none"
    policy_interpretation = (
        f"{supported_event_count} event(s) passed all gates for a supported associational pattern."
        if supported_event_count
        else "No event passed all gates for a supported associational pattern."
    )
    temporal_cfg = manifest["temporal_holdout"]
    requested_period = manifest["requested_period"].replace("-", "–")
    report = f"""# Advanced infectious-mortality mismatch analysis

**Run status:** `{manifest['status']}`
**Claim boundary:** associational and descriptive throughout; no causal or attributable-death claim.

## Principal findings

- The global grid evaluated {manifest['specification_count']} country–cause–specification rows across {manifest['specifications']} specifications. It identified **{stable_n} stable mismatch country–cause rows** in {stable_country_text}, and {sensitive_n} primary mismatches that failed measurement or threshold stability.
- The {temporal_cfg['discovery'][0]}–{temporal_cfg['discovery'][1]} discovery / {temporal_cfg['validation'][0]}–{temporal_cfg['validation'][1]} temporal holdout produced {persistent_n} persistent mismatch rows. A persistent label is replication across two historical segments, not prospective validation.
- Transition-order sensitivity classified {manifest['sequence_countries']} countries; {stable_sequence_n} retained the same modal type in at least 75% of 5/10/15-point and 4/5/6-year definitions. Modal counts were `{json.dumps(sequence_counts, ensure_ascii=False, sort_keys=True)}`; the dominance of “no dual take-off” means the available national series often do not support a discrete transition date.
- The peer benchmark is genuinely out of fold and deliberately excludes WASH and energy from prediction. Its residuals indicate contextual outliers, not policy or infrastructure effects.
- The eligibility audit found {material_bias} numeric covariates with |standardized mean difference| ≥0.20. IPW is reported only where its overlap gate passes.
- Policy-event claim-state counts: `{json.dumps(policy_counts, ensure_ascii=False, sort_keys=True)}`. A blocked event is a scientific result of a failed identification gate, not a missing output.
- Suggestive associational event patterns: {suggestive_event_text}. “Suggestive” means the direction, first stage and pretreatment fit passed, but the fit-standardized in-space placebo rank did not cross the prespecified 0.10 support threshold.

## Interpretation

The strengthened contribution is a falsifiable screening architecture: global discovery, multiverse stability, historical holdout replication, infrastructure-order phenotyping, contextual peer benchmarking, and policy-event stress tests all share explicit failure states. Results should be used to prioritize country case studies and better identified subnational work. They do not show that WASH or household energy caused mortality change.

## Main limitations

WHO GHE outcomes may be model-derived, ecological exposure averages mask household use and service quality, safely managed WASH availability is selective, endpoint trends can miss nonlinear shocks, peer prediction cannot remove unmeasured confounding, and national policy dates do not encode implementation intensity. The COVID-free endpoint and event windows reduce but do not remove comparability problems.
"""
    (REPORT_DIR / "ADVANCED_RUN_REPORT.md").write_text(report, encoding="utf-8")
    manuscript = f"""# WASH and household-energy transition mismatch in preventable child infectious mortality: a global longitudinal screening study, {requested_period}

## Abstract

**Background:** National improvements in water, sanitation, clean cooking and electricity may proceed at different speeds, while preventable child infectious mortality may or may not decline in parallel.
**Methods:** We linked WHO Global Health Estimates under-five diarrhoeal and lower-respiratory-infection mortality to World Development Indicators. We evaluated 36 prespecified measurement, endpoint and threshold specifications; split the series into discovery and temporal-holdout periods; classified WASH-versus-energy take-off order under nine definitions; estimated out-of-fold contextual peer residuals; audited selection into the safely-managed-WASH sample; and subjected five independently sourced policy dates to synthetic-control diagnostics and in-space placebos. All analyses were ecological and associational.
**Results:** {stable_n} country–cause rows in {stable_country_count} countries ({stable_country_text}) met the strict stable-mismatch rule, while {sensitive_n} primary mismatches were measurement or threshold sensitive. {persistent_n} mismatch rows persisted across the historical temporal split. {stable_sequence_n} countries had a stable infrastructure-order phenotype, although {sequence_counts.get('NO_DUAL_TAKEOFF', 0)} countries had no detectable dual take-off. Policy-event tests yielded {json.dumps(policy_counts, ensure_ascii=False, sort_keys=True)}. {policy_interpretation}
**Conclusions:** The study replaces single-threshold country ranking with an auditable stability-and-falsification framework. It identifies robust candidates—and equally importantly, fragile or blocked candidates—for targeted country research; it does not estimate infrastructure or policy effects.

## Introduction

Diarrhoeal disease and lower respiratory infections remain preventable causes of child death. Their determinants span WASH, household air pollution, energy reliability, vaccination, nutrition, health services and socioeconomic conditions. Existing cross-country analyses often estimate an average association or use total under-five mortality. We instead ask whether cause-specific mortality and two infrastructure systems follow reproducibly concordant or discordant trajectories, and whether the most policy-relevant patterns survive increasingly demanding checks.

## Methods

The frozen protocol is `docs/research/2026-07-19-infectious-advanced-protocol.md`. Outcomes were WHO GHE 2021 deaths divided by the corresponding under-five population. WASH and household energy required both component indicators. Stability required recurrence across safely managed versus at-least-basic WASH, three composite operators, full versus COVID-free endpoints, and three robust-z thresholds. The peer model used five-fold out-of-fold ridge prediction from baseline burden and non-infrastructure context. National event studies used convex donor weights, a five-year pretreatment period, exposure first-stage and prefit gates, and one-sided in-space placebos. Claim states were fixed before event estimation.

## Results

The stable mismatch core comprised {stable_country_text}. Stable rows, exact mismatch types, and cause-specific support are listed in `stable_country_profiles.csv`; no assumption is made that every listed country is stable for every cause or mismatch type. These countries retained their primary mismatch classification across the multiverse; each label is a relative screening phenotype, not an estimate of avoidable deaths. The suggestive event-pattern set comprised {suggestive_event_text}; it did not meet the stricter support threshold and is not evidence of a policy effect. See the machine-readable tables and `ADVANCED_RUN_REPORT.md`. Threshold-fragile primary-screen examples are retained in the supplement rather than promoted as discoveries.

## Discussion

The main innovation is not another cross-sectional coefficient. It is the integration of cause-specific mortality, dual-infrastructure transition order, multiverse stability, historical replication, peer-adjusted anomaly detection, and policy-event falsification in one global screen with explicit negative states. The design narrows the route from ecological discovery to country-specific follow-up without converting temporal concurrence into causation.

## Declarations requiring author confirmation

- Funding: TODO_AUTHOR
- Conflicts of interest: TODO_AUTHOR
- Author contributions: TODO_AUTHOR
- Ethics statement: secondary aggregate public data; confirm journal wording before submission.
- Data redistribution: WHO GHE redistribution/license status must be resolved before public release of derived row-level outcome files.
"""
    (REPORT_DIR / "MANUSCRIPT_DRAFT.md").write_text(manuscript, encoding="utf-8")


def run_infectious_advanced(
    config_path: str | Path = "config/infectious_advanced.yml",
    base_config_path: str | Path = "config/infectious_child_mortality.yml",
) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    if not BASE_PANEL_PATH.exists() or not BASE_MANIFEST_PATH.exists():
        raise FileNotFoundError("Run `topic-miner run-infectious-screen` before the advanced analysis")
    advanced, base = load_yaml(config_path), load_yaml(base_config_path)
    start_year = int(advanced["analysis"]["start_year"])
    end_year = int(advanced["analysis"]["end_year"])
    def write(path: Path, frame: pd.DataFrame) -> None:
        _write_frame(path, frame, start_year, end_year)

    panel = pd.read_csv(BASE_PANEL_PATH)
    base_panel_rows = int(len(panel))
    base_manifest = json.loads(BASE_MANIFEST_PATH.read_text(encoding="utf-8"))
    required_base_sources = [
        item for item in base_manifest.get("source_status", []) if bool(item.get("required", False))
    ]
    base_ready = (
        not base_manifest.get("failed_required_cause_codes")
        and int(base_manifest.get("requested_start_year", -1)) == start_year
        and int(base_manifest.get("requested_end_year", -1)) == end_year
        and int(base_manifest.get("panel_rows", -1)) == base_panel_rows
        and bool(required_base_sources)
        and all(item.get("status") in {"success", "cached_success"} for item in required_base_sources)
    )
    extra, metadata, source_status, normalized_context = _fetch_context(advanced)
    write(PROCESSED_DIR / "context_observations_including_aggregates.csv", normalized_context)
    panel = panel.merge(extra, on=["country_code", "year"], how="left")
    write(PROCESSED_DIR / "advanced_country_year_panel.csv", panel)

    specs = _run_specifications(panel, base, advanced)
    write(REPORT_DIR / "specification_results.csv", specs)
    stability = label_stability_consensus(
        specs,
        float(advanced["analysis"]["structural_support_min"]),
        float(advanced["analysis"]["strict_threshold_support_min"]),
        float(advanced["analysis"]["primary_threshold"]),
    )
    primary = specs[specs["is_primary_spec"].fillna(False)].copy()
    stability = stability.merge(primary[["country_code", "country_name", "cause_code", "cause_name", "label"]], on=["country_code", "cause_code"], how="left")
    write(REPORT_DIR / "stability_consensus.csv", stability)

    temporal = _temporal_holdout(panel, base, advanced); write(REPORT_DIR / "discovery_validation.csv", temporal)
    sequences = _transition_sequences(panel, advanced); write(REPORT_DIR / "transition_sequence.csv", sequences)
    context = _country_context(panel, metadata)
    peer = _peer_benchmark(primary, context, advanced); write(REPORT_DIR / "peer_benchmark.csv", peer)
    selection, propensity = _selection_audit(primary, context, advanced)
    write(REPORT_DIR / "selection_bias_audit.csv", selection); write(REPORT_DIR / "inclusion_propensity.csv", propensity)
    ipw_sensitivity = _ipw_signal_sensitivity(primary, propensity); write(REPORT_DIR / "ipw_signal_sensitivity.csv", ipw_sensitivity)
    sequence_outcomes = _sequence_outcomes(sequences, primary); write(REPORT_DIR / "sequence_outcome_summary.csv", sequence_outcomes)
    policy_registry = _policy_source_status(advanced["policy_events"]); write(REPORT_DIR / "policy_event_registry.csv", policy_registry)
    policies, policy_paths, placebos = _policy_events(panel, metadata, advanced, policy_registry)
    write(REPORT_DIR / "policy_event_diagnostics.csv", policies); write(REPORT_DIR / "policy_event_paths.csv", policy_paths); write(REPORT_DIR / "policy_event_placebos.csv", placebos)
    write(REPORT_DIR / "source_status.csv", pd.DataFrame(source_status))
    stable_profiles = stability[stability["stable_core"]].merge(
        temporal, on=["country_code", "cause_code"], how="left"
    ).merge(
        peer[["country_code", "cause_code", "peer_residual_z", "peer_benchmark_status"]],
        on=["country_code", "cause_code"], how="left"
    ).merge(
        sequences.drop_duplicates("country_code")[["country_code", "modal_sequence_type", "sequence_support", "sequence_stable"]],
        on="country_code", how="left"
    )
    write(REPORT_DIR / "stable_country_profiles.csv", stable_profiles)
    figure_paths = _make_figures(stability, peer, sequences, policies, policy_paths)

    specifications = int(specs[["wash_version", "composite_mode", "endpoint_window_id", "threshold"]].drop_duplicates().shape[0])
    stable_n = int(stability["stable_core"].sum())
    source_complete = bool(source_status) and all(item.get("status") == "success" for item in source_status)
    policy_sources_complete = len(policy_registry) == len(advanced["policy_events"]) and policy_registry["source_access_status"].eq("accessible").all()
    policy_results_complete = len(policies) == len(advanced["policy_events"])
    expected_specifications = (
        2
        * len(advanced["analysis"]["composite_modes"])
        * len(advanced["analysis"]["endpoint_windows"])
        * len(advanced["analysis"]["thresholds"])
    )
    completion_gates = {
        "base_screen_ready": base_ready,
        "advanced_sources_complete": source_complete,
        "specification_grid_complete": specifications == expected_specifications,
        "stability_rows_complete": len(stability) == panel["country_code"].nunique() * panel["cause_code"].nunique(),
        "temporal_rows_complete": len(temporal) == len(stability),
        "sequence_country_coverage_complete": sequences["country_code"].nunique() == panel["country_code"].nunique(),
        "peer_rows_complete": len(peer) == int(primary["screen_eligible"].fillna(False).sum()),
        "policy_sources_complete": bool(policy_sources_complete),
        "policy_results_complete": policy_results_complete,
        "figures_complete": len(figure_paths) == 4 and all(Path(path).exists() for path in figure_paths),
    }
    overall_pass = all(completion_gates.values())
    manifest = {
        "status": "PASS_ADVANCED_COMPUTATION" if overall_pass else "DEGRADED_ADVANCED_COMPUTATION",
        "started_at_utc": started,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_period": f"{start_year}-{end_year}",
        "base_panel_path": str(BASE_PANEL_PATH),
        "base_panel_sha256": _sha256(BASE_PANEL_PATH),
        "base_panel_rows": base_panel_rows,
        "base_manifest_path": str(BASE_MANIFEST_PATH),
        "base_manifest_sha256": _sha256(BASE_MANIFEST_PATH),
        "config_path": str(config_path),
        "config_sha256": _sha256(Path(config_path)),
        "specifications": specifications,
        "specification_count": int(len(specs)),
        "stable_mismatch_country_cause_rows": stable_n,
        "stable_mismatch_status": "PASS_STABLE_CORE_FOUND" if stable_n else "BLOCKED_STABLE_MISMATCH_CORE",
        "sequence_countries": int(sequences["country_code"].nunique()),
        "peer_rows": int(len(peer)),
        "policy_events": int(len(policies)),
        "policy_claim_status_counts": policies["claim_status"].value_counts().to_dict() if len(policies) else {},
        "completion_gates": completion_gates,
        "temporal_holdout": advanced["analysis"]["temporal_holdout"],
        "advanced_source_status": source_status,
        "figures": figure_paths,
        "claim_boundary": advanced["study"]["claim_boundary"],
        "public_redistribution_status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
    }
    write_json(REPORT_DIR / "advanced_manifest.json", manifest)
    _write_reports(manifest, stability, temporal, sequences, peer, selection, policies)
    return manifest

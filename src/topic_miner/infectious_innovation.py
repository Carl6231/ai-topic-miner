from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, PolynomialFeatures, StandardScaler


SEQUENCE_TYPES = (
    "WASH_FIRST",
    "ENERGY_FIRST",
    "SYNCHRONOUS",
    "WASH_ONLY",
    "ENERGY_ONLY",
    "NO_DUAL_TAKEOFF",
    "ALREADY_HIGH_BOTH",
)

STATE_TYPES = (
    "DOUBLE_GAP",
    "WASH_LEADING",
    "ENERGY_LEADING",
    "DUAL_PROTECTION",
)


def _value(row: Mapping[str, Any] | pd.Series, key: str, default: Any = None) -> Any:
    value = row.get(key, default)
    return default if value is None else value


def sequence_support(definitions: pd.DataFrame) -> pd.DataFrame:
    """Summarize empirical model support across prespecified sequence definitions.

    The resulting proportions are model-averaging support, not calibrated
    posterior probabilities or causal pathway probabilities.
    """
    required = {"country_code", "sequence_type"}
    missing = required - set(definitions.columns)
    if missing:
        raise ValueError(f"Missing sequence-definition columns: {sorted(missing)}")
    rows: list[dict[str, Any]] = []
    for country_code, group in definitions.groupby("country_code", sort=True):
        counts = group["sequence_type"].value_counts()
        total = int(len(group))
        support = {sequence: float(counts.get(sequence, 0) / total) for sequence in SEQUENCE_TYPES}
        modal = max(SEQUENCE_TYPES, key=lambda sequence: (support[sequence], -SEQUENCE_TYPES.index(sequence)))
        nonzero = np.asarray([item for item in support.values() if item > 0], dtype=float)
        entropy = float(-(nonzero * np.log(nonzero)).sum() / math.log(len(SEQUENCE_TYPES)))
        row: dict[str, Any] = {
            "country_code": country_code,
            "sequence_definitions": total,
            "modal_sequence_type": modal,
            "modal_support": support[modal],
            "sequence_entropy": entropy,
            "model_support_interpretation": "EMPIRICAL_MODEL_SUPPORT_NOT_POSTERIOR_PROBABILITY",
        }
        row.update({f"support_{sequence.lower()}": value for sequence, value in support.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def classify_identifiability(
    row: Mapping[str, Any] | pd.Series,
    *,
    min_observed_years: int = 10,
    already_high_threshold: float = 90.0,
    clear_support: float = 0.80,
    material_gain_pp: float = 5.0,
    minimum_definition_coverage: float = 0.75,
) -> str:
    wash_years = int(_value(row, "wash_observed_years", 0) or 0)
    energy_years = int(_value(row, "energy_observed_years", 0) or 0)
    if wash_years < min_observed_years or energy_years < min_observed_years:
        return "COVERAGE_BLOCKED"

    definition_coverage = _value(row, "definition_coverage", None)
    if definition_coverage is not None and float(definition_coverage) < minimum_definition_coverage:
        return "MEASUREMENT_SENSITIVE"

    wash_start = pd.to_numeric(pd.Series([_value(row, "wash_start")]), errors="coerce").iloc[0]
    energy_start = pd.to_numeric(pd.Series([_value(row, "energy_start")]), errors="coerce").iloc[0]
    if pd.notna(wash_start) and pd.notna(energy_start):
        if wash_start >= already_high_threshold and energy_start >= already_high_threshold:
            ceiling_support = _value(row, "support_already_high_both", None)
            if ceiling_support is None or float(ceiling_support) >= clear_support:
                return "ALREADY_HIGH_CEILING"

    modal = str(_value(row, "modal_sequence_type", ""))
    modal_support = float(_value(row, "modal_support", 0.0) or 0.0)
    clear_labels = {
        "WASH_FIRST": "IDENTIFIABLE_WASH_FIRST",
        "ENERGY_FIRST": "IDENTIFIABLE_ENERGY_FIRST",
        "SYNCHRONOUS": "IDENTIFIABLE_SYNCHRONOUS",
        "WASH_ONLY": "PARTIAL_WASH_ONLY",
        "ENERGY_ONLY": "PARTIAL_ENERGY_ONLY",
    }
    if modal in clear_labels and modal_support >= clear_support:
        return clear_labels[modal]

    wash_end = pd.to_numeric(pd.Series([_value(row, "wash_end")]), errors="coerce").iloc[0]
    energy_end = pd.to_numeric(pd.Series([_value(row, "energy_end")]), errors="coerce").iloc[0]
    if modal == "NO_DUAL_TAKEOFF" and modal_support >= clear_support:
        if pd.isna(wash_start) or pd.isna(energy_start) or pd.isna(wash_end) or pd.isna(energy_end):
            return "COVERAGE_BLOCKED"
        wash_gain = float(wash_end - wash_start)
        energy_gain = float(energy_end - energy_start)
        if abs(wash_gain) < material_gain_pp and abs(energy_gain) < material_gain_pp:
            return "TRUE_NO_TRANSITION"
        return "GRADUAL_NONDISCRETE_TRANSITION"

    return "MEASUREMENT_SENSITIVE"


def fuzzy_infrastructure_states(
    panel: pd.DataFrame,
    *,
    threshold: float = 50.0,
    scale: float = 8.0,
    wash_column: str = "wash_access",
    energy_column: str = "household_energy_access",
) -> pd.DataFrame:
    """Map continuous access to four fuzzy infrastructure states."""
    if scale <= 0:
        raise ValueError("scale must be positive")
    required = {"country_code", "year", wash_column, energy_column}
    missing = required - set(panel.columns)
    if missing:
        raise ValueError(f"Missing state columns: {sorted(missing)}")
    out = panel.copy()
    wash = pd.to_numeric(out[wash_column], errors="coerce")
    energy = pd.to_numeric(out[energy_column], errors="coerce")
    p_wash = 1.0 / (1.0 + np.exp(-np.clip((wash - threshold) / scale, -35, 35)))
    p_energy = 1.0 / (1.0 + np.exp(-np.clip((energy - threshold) / scale, -35, 35)))
    out["p_double_gap"] = (1.0 - p_wash) * (1.0 - p_energy)
    out["p_wash_leading"] = p_wash * (1.0 - p_energy)
    out["p_energy_leading"] = (1.0 - p_wash) * p_energy
    out["p_dual_protection"] = p_wash * p_energy
    probability_columns = [
        "p_double_gap",
        "p_wash_leading",
        "p_energy_leading",
        "p_dual_protection",
    ]
    complete = wash.notna() & energy.notna()
    labels = np.asarray(STATE_TYPES, dtype=object)
    out["modal_state"] = None
    if complete.any():
        out.loc[complete, "modal_state"] = labels[
            np.argmax(out.loc[complete, probability_columns].to_numpy(dtype=float), axis=1)
        ]
    out["state_confidence"] = out[probability_columns].max(axis=1).where(complete)
    out["state_status"] = np.where(complete, "OBSERVED", "BLOCKED_EXPOSURE_COVERAGE")
    out["state_threshold"] = float(threshold)
    out["state_scale"] = float(scale)
    return out


def transition_matrix(
    states: pd.DataFrame,
    *,
    strata: Sequence[str] = (),
) -> pd.DataFrame:
    """Count observed consecutive-year state transitions once per country."""
    required = {"country_code", "year", "modal_state", "state_status", *strata}
    missing = required - set(states.columns)
    if missing:
        raise ValueError(f"Missing transition columns: {sorted(missing)}")
    observed = states.loc[states["state_status"].eq("OBSERVED")].copy()
    observed = observed.drop_duplicates(["country_code", "year"]).sort_values(["country_code", "year"])
    observed["to_state"] = observed.groupby("country_code")["modal_state"].shift(-1)
    observed["to_year"] = observed.groupby("country_code")["year"].shift(-1)
    observed = observed.loc[observed["to_year"].eq(observed["year"] + 1)].copy()
    observed = observed.rename(columns={"modal_state": "from_state"})
    group_columns = [*strata, "from_state", "to_state"]
    if observed.empty:
        return pd.DataFrame(columns=[*group_columns, "transition_count", "transition_probability"])
    result = observed.groupby(group_columns, dropna=False).size().rename("transition_count").reset_index()
    denominator_columns = [*strata, "from_state"]
    result["transition_probability"] = result["transition_count"] / result.groupby(
        denominator_columns, dropna=False
    )["transition_count"].transform("sum")
    return result


def complementarity_cross_validation(
    data: pd.DataFrame,
    *,
    outcome: str = "under5_death_rate_per_100k_annual_change",
    wash_gain: str = "wash_access_annual_change",
    energy_gain: str = "household_energy_access_annual_change",
    nuisance_numeric: Sequence[str] = ("baseline_log_mortality",),
    categorical: Sequence[str] = ("cause_code",),
    folds: int = 5,
    ridge_alpha: float = 10.0,
    bootstrap_replicates: int = 1000,
    minimum_relative_rmse_improvement: float = 0.02,
    minimum_bootstrap_support: float = 0.90,
    seed: int = 20260721,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare prespecified service formulations with country-grouped CV.

    This is a predictive/descriptive comparison. It does not identify a
    biological interaction, causal synergy, mediation path, or policy effect.
    """
    required = {"country_code", outcome, wash_gain, energy_gain, *nuisance_numeric, *categorical}
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Missing complementarity columns: {sorted(missing)}")
    frame = data.dropna(subset=["country_code", outcome, wash_gain, energy_gain]).copy().reset_index(drop=True)
    if frame["country_code"].nunique() < 3:
        raise ValueError("At least three countries are required for grouped cross-validation")
    frame["service_bottleneck_gain"] = frame[[wash_gain, energy_gain]].min(axis=1)
    y = pd.to_numeric(frame[outcome], errors="coerce").to_numpy(dtype=float)
    groups = frame["country_code"].astype(str).to_numpy()
    n_splits = min(int(folds), int(pd.Series(groups).nunique()))
    splitter = GroupKFold(n_splits=n_splits)

    model_columns = {
        "baseline_context": [],
        "additive": [wash_gain, energy_gain],
        "interaction": [wash_gain, energy_gain],
        "bottleneck": ["service_bottleneck_gain"],
        "two_dimensional_smooth": [wash_gain, energy_gain],
    }
    predictions: dict[str, np.ndarray] = {}
    rows: list[dict[str, Any]] = []
    for model_name, exposure_columns in model_columns.items():
        transformers: list[tuple[str, Any, list[str]]] = []
        if nuisance_numeric:
            transformers.append(
                (
                    "nuisance",
                    Pipeline(
                        [
                            ("impute", SimpleImputer(strategy="median")),
                            ("scale", StandardScaler()),
                        ]
                    ),
                    list(nuisance_numeric),
                )
            )
        if categorical:
            transformers.append(
                (
                    "categorical",
                    Pipeline(
                        [
                            ("impute", SimpleImputer(strategy="most_frequent")),
                            ("onehot", OneHotEncoder(handle_unknown="ignore")),
                        ]
                    ),
                    list(categorical),
                )
            )
        if exposure_columns:
            exposure_steps: list[tuple[str, Any]] = [("impute", SimpleImputer(strategy="median"))]
            if model_name == "interaction":
                exposure_steps.append(
                    ("surface", PolynomialFeatures(degree=2, include_bias=False, interaction_only=True))
                )
            elif model_name == "two_dimensional_smooth":
                exposure_steps.append(("surface", PolynomialFeatures(degree=3, include_bias=False)))
            exposure_steps.append(("scale", StandardScaler()))
            transformers.append(("exposure", Pipeline(exposure_steps), exposure_columns))
        preprocessor = ColumnTransformer(transformers)
        estimator = Pipeline(
            [("preprocess", preprocessor), ("ridge", Ridge(alpha=float(ridge_alpha)))]
        )
        predicted = cross_val_predict(estimator, frame, y, groups=groups, cv=splitter)
        predictions[model_name] = predicted
        error = y - predicted
        rows.append(
            {
                "model": model_name,
                "rows": int(len(frame)),
                "countries": int(pd.Series(groups).nunique()),
                "folds": n_splits,
                "oof_rmse": float(np.sqrt(np.mean(np.square(error)))),
                "oof_mae": float(np.mean(np.abs(error))),
                "formulation": {
                    "baseline_context": "context only",
                    "additive": "separate linear WASH and energy gains",
                    "interaction": "additive gains plus WASH-by-energy product",
                    "bottleneck": "minimum of WASH and energy gain",
                    "two_dimensional_smooth": "degree-3 two-dimensional polynomial surface",
                }[model_name],
            }
        )

    summary = pd.DataFrame(rows)
    additive_prediction = predictions["additive"]
    additive_rmse = float(summary.loc[summary["model"].eq("additive"), "oof_rmse"].iloc[0])
    rng = np.random.default_rng(seed)
    unique_groups = np.unique(groups)
    for model_name in ("interaction", "bottleneck", "two_dimensional_smooth"):
        candidate_prediction = predictions[model_name]
        candidate_rmse = float(summary.loc[summary["model"].eq(model_name), "oof_rmse"].iloc[0])
        differences = []
        for _ in range(int(bootstrap_replicates)):
            sampled_groups = rng.choice(unique_groups, size=len(unique_groups), replace=True)
            sampled_indices = np.concatenate([np.flatnonzero(groups == group) for group in sampled_groups])
            additive_boot = np.sqrt(np.mean(np.square(y[sampled_indices] - additive_prediction[sampled_indices])))
            candidate_boot = np.sqrt(np.mean(np.square(y[sampled_indices] - candidate_prediction[sampled_indices])))
            differences.append(float(additive_boot - candidate_boot))
        differences_array = np.asarray(differences, dtype=float)
        relative_improvement = (additive_rmse - candidate_rmse) / additive_rmse if additive_rmse > 0 else 0.0
        bootstrap_support = float(np.mean(differences_array > 0)) if len(differences_array) else np.nan
        supported = bool(
            relative_improvement >= minimum_relative_rmse_improvement
            and bootstrap_support >= minimum_bootstrap_support
        )
        state = {
            "interaction": "SUPPORT_DESCRIPTIVE_COMPLEMENTARITY",
            "bottleneck": "SUPPORT_BOTTLENECK_CONSISTENT_ASSOCIATION",
            "two_dimensional_smooth": "SUPPORT_NONLINEAR_ASSOCIATION",
        }[model_name] if supported else "NO_OUT_OF_COUNTRY_PREDICTIVE_SUPPORT"
        mask = summary["model"].eq(model_name)
        summary.loc[mask, "rmse_improvement_vs_additive"] = additive_rmse - candidate_rmse
        summary.loc[mask, "relative_rmse_improvement_vs_additive"] = relative_improvement
        summary.loc[mask, "cluster_bootstrap_ci_low"] = (
            float(np.quantile(differences_array, 0.025)) if len(differences_array) else np.nan
        )
        summary.loc[mask, "cluster_bootstrap_ci_high"] = (
            float(np.quantile(differences_array, 0.975)) if len(differences_array) else np.nan
        )
        summary.loc[mask, "bootstrap_probability_improvement"] = bootstrap_support
        summary.loc[mask, "support_status"] = state
    summary.loc[summary["model"].isin(["baseline_context", "additive"]), "support_status"] = "REFERENCE_MODEL"
    summary["claim_boundary"] = (
        "Country-grouped predictive association only; no causal synergy, mechanism, mediation, or policy effect."
    )

    prediction_frame = frame[["country_code", *categorical, outcome]].copy()
    for model_name, values in predictions.items():
        prediction_frame[f"prediction_{model_name}"] = values
        prediction_frame[f"residual_{model_name}"] = y - values
    return summary, prediction_frame


def evidence_state(row: Mapping[str, Any] | pd.Series) -> str:
    if not bool(_value(row, "screen_eligible", False)):
        return "BLOCKED_CORE_COVERAGE"
    if _value(row, "ipw_status") != "PASS_OVERLAP":
        return "SELECTION_OVERLAP_LIMITED"
    if _value(row, "quality_validation_status") != "PASS_WDI_JMP_RECONCILIATION":
        return "SERVICE_SOURCE_DIVERGENCE"
    policy = str(_value(row, "policy_claim_status", "NO_REGISTERED_POLICY_EVENT"))
    if bool(_value(row, "stable_core", False)):
        if policy.startswith("BLOCKED_"):
            return "ROBUST_GAP_POLICY_DIAGNOSTIC_BLOCKED"
        persistent = _value(row, "temporal_replication_status") == "PERSISTENT"
        sequence_clear = str(_value(row, "identifiability_status", "")).startswith("IDENTIFIABLE_")
        micro_pass = _value(row, "micro_validation_status") == "PASS_WASH_INEQUALITY_VALIDATION"
        peer = _value(row, "peer_benchmark_status")
        if persistent and sequence_clear and micro_pass and peer == "WORSE_THAN_CONTEXT_PEERS":
            return "ROBUST_CONTEXT_ANOMALY_PRIORITY"
        if persistent and sequence_clear and micro_pass:
            return "ROBUST_DESCRIPTIVE_PRIORITY"
        if peer == "WORSE_THAN_CONTEXT_PEERS":
            return "ROBUST_GAP_WORSE_THAN_CONTEXT_PEERS"
        if peer == "BETTER_THAN_CONTEXT_PEERS":
            return "ROBUST_GAP_BETTER_THAN_CONTEXT_PEERS"
        return "ROBUST_GAP_MECHANISM_UNRESOLVED"
    if _value(row, "stability_status") == "MEASUREMENT_OR_THRESHOLD_SENSITIVE":
        return "FRAGILE_SCREEN"
    if policy in {"SUGGESTIVE_EVENT_PATTERN", "SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN"}:
        return "POLICY_PATTERN_REQUIRES_CAUSAL_FOLLOWUP"
    if _value(row, "peer_benchmark_status") == "WORSE_THAN_CONTEXT_PEERS":
        return "CONTEXT_PEER_ANOMALY_NOT_STABLE"
    return "NO_STABLE_PRIMARY_MISMATCH"


def evidence_domain_audit(row: Mapping[str, Any] | pd.Series) -> dict[str, str]:
    def normalized(key: str, missing: str = "MISSING") -> str:
        value = _value(row, key, None)
        return missing if value is None or pd.isna(value) else str(value)

    domains = {
        "measurement": normalized("stability_status"),
        "temporal": normalized("temporal_replication_status"),
        "peer": normalized("peer_benchmark_status", "BLOCKED_PEER_COVERAGE"),
        "selection": normalized("ipw_status"),
        "sequence": normalized("identifiability_status"),
        "service": normalized("quality_validation_status"),
        "micro": normalized("micro_validation_status"),
        "policy": normalized("policy_claim_status", "NO_REGISTERED_POLICY_EVENT"),
    }
    limiting = []
    if not bool(_value(row, "screen_eligible", False)):
        limiting.append("core_coverage")
    if domains["measurement"] == "MEASUREMENT_OR_THRESHOLD_SENSITIVE":
        limiting.append("measurement")
    if domains["temporal"].startswith("BLOCKED_"):
        limiting.append("temporal")
    if domains["peer"].startswith("BLOCKED_"):
        limiting.append("peer")
    if domains["selection"] != "PASS_OVERLAP":
        limiting.append("selection")
    if not domains["sequence"].startswith("IDENTIFIABLE_"):
        limiting.append("sequence")
    if domains["service"] != "PASS_WDI_JMP_RECONCILIATION":
        limiting.append("service")
    if bool(_value(row, "stable_core", False)) and domains["micro"] != "PASS_WASH_INEQUALITY_VALIDATION":
        limiting.append("micro")
    if domains["policy"].startswith("BLOCKED_"):
        limiting.append("policy")
    return {
        "evidence_domain_summary": "|".join(f"{key}={value}" for key, value in domains.items()),
        "evidence_limiting_domains": ";".join(limiting) if limiting else "NONE",
    }


def research_priority(row: Mapping[str, Any] | pd.Series) -> dict[str, Any]:
    """Score expected value of additional research, never country performance."""
    if not bool(_value(row, "screen_eligible", False)):
        return {
            "voi_score": 0.0,
            "voi_tier": "BLOCKED_CORE_COVERAGE",
            "ranking_boundary": "RESEARCH_PRIORITY_NOT_COUNTRY_PERFORMANCE",
        }
    score = 0.0
    score += 30.0 if bool(_value(row, "stable_core", False)) else 0.0
    score += 20.0 if _value(row, "temporal_replication_status") == "PERSISTENT" else 0.0
    score += 15.0 if _value(row, "peer_benchmark_status") == "WORSE_THAN_CONTEXT_PEERS" else 5.0
    entropy = float(np.clip(_value(row, "sequence_entropy", 0.0) or 0.0, 0.0, 1.0))
    score += 20.0 * entropy
    score += 10.0 if _value(row, "micro_validation_status") == "PASS_WASH_INEQUALITY_VALIDATION" else 0.0
    score += 5.0 if _value(row, "quality_validation_status") == "PASS_WDI_JMP_RECONCILIATION" else 0.0
    score = float(np.clip(score, 0.0, 100.0))
    tier = "TIER_1_TARGETED_FOLLOWUP" if score >= 70 else (
        "TIER_2_VALIDATION" if score >= 45 else "TIER_3_LOWER_IMMEDIATE_VOI"
    )
    return {
        "voi_score": score,
        "voi_tier": tier,
        "ranking_boundary": "RESEARCH_PRIORITY_NOT_COUNTRY_PERFORMANCE",
    }

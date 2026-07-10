from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    candidate_type: str
    title_seed: str
    method: str
    score: float
    outcome_indicator: str
    driver_indicator: str
    themes: str
    n_obs: int
    n_countries: int
    year_min_used: int
    year_max_used: int
    n_obs_used: int
    n_countries_used: int
    n_years_used: int
    driver_indicators: str
    missingness_flag: str
    coverage_warning: str
    evidence_country_codes: str
    evidence_year_range: str
    evidence_json: str
    caveats: str


def _candidate_id(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:12]


def _zscore(values: pd.Series | np.ndarray) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    mean = np.nanmean(arr)
    std = np.nanstd(arr)
    if not np.isfinite(std) or std == 0:
        return np.zeros_like(arr, dtype=float)
    return (arr - mean) / std


def _safe_corr(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3:
        return 0.0
    if np.nanstd(a) == 0 or np.nanstd(b) == 0:
        return 0.0
    corr = float(np.corrcoef(a, b)[0, 1])
    if not np.isfinite(corr):
        return 0.0
    return corr


def filter_observations_for_analysis(obs: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    out = obs.copy()
    start_year = int(config.get("start_year", 1990))
    end_year = int(config.get("end_year", 2023))
    out = out[(out["year"] >= start_year) & (out["year"] <= end_year)]
    if (
        bool(config.get("countries_only", True))
        and not bool(config.get("allow_aggregates", False))
        and "is_real_country" in out.columns
    ):
        out = out[out["is_real_country"].fillna(False).astype(bool)]
    return out


def _quality_flags(n_countries: int, n_years: int, missing_rate: float = 0.0, extra: str = "") -> tuple[str, str]:
    if missing_rate >= 0.50:
        missingness_flag = "high_missingness"
    elif missing_rate >= 0.25:
        missingness_flag = "moderate_missingness"
    else:
        missingness_flag = "low_missingness"

    warnings = []
    if n_countries < 80:
        warnings.append("low_country_coverage")
    elif n_countries < 180:
        warnings.append("moderate_country_coverage")
    if n_years < 15:
        warnings.append("short_time_window")
    if extra:
        warnings.append(extra)
    return missingness_flag, "; ".join(warnings) if warnings else "none"


def _country_codes(values: pd.Series | list[Any], limit: int | None = None) -> str:
    seen = []
    for value in list(values):
        code = str(value)
        if code and code not in seen:
            seen.append(code)
        if limit is not None and len(seen) >= limit:
            break
    return ",".join(seen)


def build_indicator_profile(obs: pd.DataFrame) -> pd.DataFrame:
    if obs.empty:
        return pd.DataFrame()
    grouped = obs.dropna(subset=["value"]).groupby("indicator_id", dropna=False)
    profile = grouped.agg(
        indicator_name=("indicator_name", "first"),
        source=("source", lambda s: ",".join(sorted(set(map(str, s))))),
        theme=("theme", "first"),
        role=("role", "first"),
        direction=("direction", "first"),
        unit=("unit", "first"),
        n_obs=("value", "size"),
        n_countries=("country_code", "nunique"),
        year_min=("year", "min"),
        year_max=("year", "max"),
        value_min=("value", "min"),
        value_median=("value", "median"),
        value_max=("value", "max"),
    ).reset_index()
    profile["year_span"] = profile["year_max"] - profile["year_min"] + 1
    profile = profile.sort_values(["n_countries", "n_obs"], ascending=False)
    return profile


def _metadata_by_indicator(obs: pd.DataFrame) -> dict[str, dict[str, Any]]:
    cols = [
        "indicator_id",
        "indicator_name",
        "source",
        "theme",
        "role",
        "direction",
        "unit",
    ]
    meta = obs[cols].drop_duplicates("indicator_id").set_index("indicator_id")
    return meta.to_dict(orient="index")


def _pivot_observations(obs: pd.DataFrame) -> pd.DataFrame:
    clean = obs.dropna(subset=["country_code", "year", "indicator_id", "value"]).copy()
    clean["year"] = clean["year"].astype(int)
    return clean.pivot_table(
        index=["country_code", "country_name", "year"],
        columns="indicator_id",
        values="value",
        aggfunc="mean",
    )


def residual_anomaly_scan(obs: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    start_year = int(config.get("start_year", 1990))
    end_year = int(config.get("end_year", 2023))
    min_obs = int(config.get("min_pair_obs", 120))
    min_countries = int(config.get("min_pair_countries", 25))
    min_country_obs = int(config.get("min_country_obs", 8))

    obs = filter_observations_for_analysis(obs, config)
    meta = _metadata_by_indicator(obs)
    pivot = _pivot_observations(obs)
    indicators = list(pivot.columns)
    candidates: list[Candidate] = []

    for outcome in indicators:
        for driver in indicators:
            if outcome == driver:
                continue
            pair = pivot[[outcome, driver]].dropna().reset_index()
            if len(pair) < min_obs or pair["country_code"].nunique() < min_countries:
                continue

            y = _zscore(pair[outcome])
            x = _zscore(pair[driver])
            year = _zscore(pair["year"])
            design = np.column_stack([np.ones(len(pair)), x, year])
            try:
                beta = np.linalg.lstsq(design, y, rcond=None)[0]
            except np.linalg.LinAlgError:
                continue
            residual = y - design @ beta
            pair = pair.assign(residual=residual)

            country_resid = (
                pair.groupby(["country_code", "country_name"])
                .agg(mean_residual=("residual", "mean"), n=("residual", "size"))
                .reset_index()
            )
            country_resid = country_resid[country_resid["n"] >= min_country_obs]
            if country_resid.empty:
                continue

            max_abs = float(country_resid["mean_residual"].abs().max())
            corr = _safe_corr(x, y)
            if abs(corr) < 0.20 and max_abs < 0.90:
                continue

            outcome_meta = meta.get(outcome, {})
            driver_meta = meta.get(driver, {})
            cross_theme = outcome_meta.get("theme") != driver_meta.get("theme")
            coverage_score = min(1.0, len(pair) / 2500) * min(1.0, pair["country_code"].nunique() / 80)
            anomaly_score = min(1.0, max_abs / 2.5)
            corr_score = min(1.0, abs(corr))
            score = 0.35 * anomaly_score + 0.25 * coverage_score + 0.20 * corr_score + (0.20 if cross_theme else 0.05)

            top_high = country_resid.sort_values("mean_residual", ascending=False).head(5)
            top_low = country_resid.sort_values("mean_residual", ascending=True).head(5)
            year_min = int(pair["year"].min())
            year_max = int(pair["year"].max())
            n_years = int(pair["year"].nunique())
            possible = max(1, int(pair["country_code"].nunique()) * n_years)
            missing_rate = max(0.0, 1.0 - (len(pair) / possible))
            missingness_flag, coverage_warning = _quality_flags(
                int(pair["country_code"].nunique()),
                n_years,
                missing_rate,
            )
            evidence_country_codes = _country_codes(
                pd.concat([top_high["country_code"], top_low["country_code"]]),
                limit=10,
            )
            evidence = {
                "relation": {
                    "outcome": outcome,
                    "driver": driver,
                    "outcome_name": outcome_meta.get("indicator_name", outcome),
                    "driver_name": driver_meta.get("indicator_name", driver),
                    "correlation_z": round(corr, 3),
                    "model": "z(outcome) ~ z(driver) + z(year)",
                    "year_min": year_min,
                    "year_max": year_max,
                },
                "high_residual_countries": top_high.to_dict(orient="records"),
                "low_residual_countries": top_low.to_dict(orient="records"),
            }
            title = (
                f"哪些国家的“{outcome_meta.get('indicator_name', outcome)}”在控制“"
                f"{driver_meta.get('indicator_name', driver)}”和年份后系统性偏离预期？"
            )
            payload = {"type": "residual", "outcome": outcome, "driver": driver}
            candidates.append(
                Candidate(
                    candidate_id=_candidate_id(payload),
                    candidate_type="residual_anomaly",
                    title_seed=title,
                    method="Residual scan: standardized OLS residuals by country",
                    score=round(score, 4),
                    outcome_indicator=outcome,
                    driver_indicator=driver,
                    themes=f"{outcome_meta.get('theme', 'unknown')} × {driver_meta.get('theme', 'unknown')}",
                    n_obs=int(len(pair)),
                    n_countries=int(pair["country_code"].nunique()),
                    year_min_used=year_min,
                    year_max_used=year_max,
                    n_obs_used=int(len(pair)),
                    n_countries_used=int(pair["country_code"].nunique()),
                    n_years_used=n_years,
                    driver_indicators=driver,
                    missingness_flag=missingness_flag,
                    coverage_warning=coverage_warning,
                    evidence_country_codes=evidence_country_codes,
                    evidence_year_range=f"{year_min}-{year_max}",
                    evidence_json=json.dumps(evidence, ensure_ascii=False),
                    caveats="Descriptive screen only; residuals can reflect omitted variables, measurement differences, or data coverage artifacts.",
                )
            )

    if not candidates:
        return pd.DataFrame()
    return pd.DataFrame([c.__dict__ for c in candidates]).sort_values("score", ascending=False)


def _country_change(df: pd.DataFrame, indicator: str, start_year: int, end_year: int) -> pd.DataFrame:
    sub = df[[indicator]].dropna().reset_index()
    sub = sub[(sub["year"] >= start_year) & (sub["year"] <= end_year)]
    if sub.empty:
        return pd.DataFrame()

    rows = []
    for (code, name), g in sub.groupby(["country_code", "country_name"]):
        g = g.sort_values("year")
        if len(g) < 2:
            continue
        first = g.iloc[0]
        last = g.iloc[-1]
        if int(last["year"]) - int(first["year"]) < 8:
            continue
        rows.append(
            {
                "country_code": code,
                "country_name": name,
                "start_year": int(first["year"]),
                "end_year": int(last["year"]),
                "start_value": float(first[indicator]),
                "end_value": float(last[indicator]),
                "delta": float(last[indicator] - first[indicator]),
            }
        )
    return pd.DataFrame(rows)


def _improvement(delta: pd.Series, direction: str) -> pd.Series:
    if direction == "lower_is_better":
        return -delta
    if direction == "higher_is_better":
        return delta
    return delta.abs() * 0.0


def decoupling_scan(obs: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    start_year = int(config.get("start_year", 1990))
    end_year = int(config.get("end_year", 2023))
    obs = filter_observations_for_analysis(obs, config)
    meta = _metadata_by_indicator(obs)
    pivot = _pivot_observations(obs)

    welfare = [k for k, v in meta.items() if v.get("role") == "welfare" and v.get("direction") in {"higher_is_better", "lower_is_better"}]
    pressure = [k for k, v in meta.items() if v.get("role") == "pressure" and v.get("direction") in {"higher_is_better", "lower_is_better"}]

    candidates: list[Candidate] = []
    for outcome in welfare:
        out_change = _country_change(pivot, outcome, start_year, end_year)
        if out_change.empty:
            continue
        out_change = out_change.assign(
            welfare_improvement=_improvement(out_change["delta"], meta[outcome].get("direction", "neutral"))
        )
        for burden in pressure:
            pr_change = _country_change(pivot, burden, start_year, end_year)
            if pr_change.empty:
                continue
            merged = out_change.merge(
                pr_change[
                    [
                        "country_code",
                        "country_name",
                        "start_year",
                        "end_year",
                        "delta",
                        "start_value",
                        "end_value",
                    ]
                ],
                on=["country_code", "country_name"],
                suffixes=("_welfare", "_pressure"),
            )
            if len(merged) < 20:
                continue

            pressure_direction = meta[burden].get("direction", "neutral")
            # For pressure indicators, improvement means a smaller burden.
            pressure_improvement = _improvement(merged["delta_pressure"], pressure_direction)
            merged = merged.assign(pressure_improvement=pressure_improvement)

            welfare_threshold = max(0.0, float(merged["welfare_improvement"].median()))
            pressure_threshold = float(merged["pressure_improvement"].median())
            selected = merged[(merged["welfare_improvement"] > welfare_threshold) & (merged["pressure_improvement"] >= pressure_threshold)]
            if selected.empty:
                continue

            selected = selected.assign(
                combined_score=_zscore(selected["welfare_improvement"]) + _zscore(selected["pressure_improvement"])
            ).sort_values("combined_score", ascending=False)
            top = selected.head(8)
            if len(top) < 3:
                continue

            endpoint_start_columns = ["start_year_welfare", "start_year_pressure"]
            endpoint_end_columns = ["end_year_welfare", "end_year_pressure"]
            outcome_start_year = int(top["start_year_welfare"].min())
            outcome_end_year = int(top["end_year_welfare"].max())
            pressure_start_year = int(top["start_year_pressure"].min())
            pressure_end_year = int(top["end_year_pressure"].max())
            actual_start_year = int(top[endpoint_start_columns].min().min())
            actual_end_year = int(top[endpoint_end_columns].max().max())
            endpoint_complete = (
                top["start_year_welfare"].eq(start_year)
                & top["start_year_pressure"].eq(start_year)
                & top["end_year_welfare"].eq(end_year)
                & top["end_year_pressure"].eq(end_year)
            )
            n_years = actual_end_year - actual_start_year + 1
            missingness_flag, coverage_warning = _quality_flags(
                int(merged["country_code"].nunique()),
                n_years,
                0.0,
                "endpoint_window_varies" if not bool(endpoint_complete.all()) else "",
            )
            evidence_country_codes = _country_codes(top["country_code"], limit=8)
            evidence_year_range = f"{actual_start_year}-{actual_end_year}"
            if (outcome_start_year, outcome_end_year) != (pressure_start_year, pressure_end_year):
                evidence_year_range = (
                    f"outcome:{outcome_start_year}-{outcome_end_year}; "
                    f"driver:{pressure_start_year}-{pressure_end_year}"
                )
            score = 0.30 + 0.30 * min(1.0, len(merged) / 100) + 0.25 * min(1.0, float(top["combined_score"].max()) / 3) + 0.15
            evidence = {
                "outcome": outcome,
                "pressure": burden,
                "outcome_name": meta[outcome].get("indicator_name", outcome),
                "pressure_name": meta[burden].get("indicator_name", burden),
                "window": [start_year, end_year],
                "endpoint_coverage": {
                    "configured_window": [start_year, end_year],
                    "year_min_used": actual_start_year,
                    "year_max_used": actual_end_year,
                    "outcome_year_range": f"{outcome_start_year}-{outcome_end_year}",
                    "driver_year_range": f"{pressure_start_year}-{pressure_end_year}",
                    "n_selected_countries": int(len(top)),
                    "n_complete_selected_countries": int(endpoint_complete.sum()),
                    "country_endpoint_years": top[
                        [
                            "country_code",
                            "country_name",
                            "start_year_welfare",
                            "end_year_welfare",
                            "start_year_pressure",
                            "end_year_pressure",
                        ]
                    ].to_dict(orient="records"),
                },
                "selection_rule": "welfare improvement above median and pressure improvement at or above median",
                "top_countries": top.to_dict(orient="records"),
            }
            title = (
                f"哪些国家实现了“{meta[outcome].get('indicator_name', outcome)}”改善，同时没有同步扩大“"
                f"{meta[burden].get('indicator_name', burden)}”压力？"
            )
            payload = {"type": "decoupling", "outcome": outcome, "pressure": burden, "start": start_year, "end": end_year}
            candidates.append(
                Candidate(
                    candidate_id=_candidate_id(payload),
                    candidate_type="decoupling",
                    title_seed=title,
                    method="Change-window decoupling scan",
                    score=round(float(score), 4),
                    outcome_indicator=outcome,
                    driver_indicator=burden,
                    themes=f"{meta[outcome].get('theme', 'unknown')} × {meta[burden].get('theme', 'unknown')}",
                    n_obs=int(len(merged)),
                    n_countries=int(merged["country_code"].nunique()),
                    year_min_used=actual_start_year,
                    year_max_used=actual_end_year,
                    n_obs_used=int(len(merged)),
                    n_countries_used=int(merged["country_code"].nunique()),
                    n_years_used=n_years,
                    driver_indicators=burden,
                    missingness_flag=missingness_flag,
                    coverage_warning=coverage_warning,
                    evidence_country_codes=evidence_country_codes,
                    evidence_year_range=evidence_year_range,
                    evidence_json=json.dumps(evidence, ensure_ascii=False),
                    caveats="Depends on start/end window and indicator direction; country endpoints can fall inside the configured window, so inspect endpoint coverage and trajectories before interpreting.",
                )
            )
    if not candidates:
        return pd.DataFrame()
    return pd.DataFrame([c.__dict__ for c in candidates]).sort_values("score", ascending=False)


def _record_method_status(
    method_statuses: list[dict[str, Any]] | None,
    method: str,
    status: str,
    reason: str,
    candidate_count: int,
) -> None:
    if method_statuses is not None:
        method_statuses.append(
            {
                "method": method,
                "status": status,
                "reason": reason,
                "candidate_count": candidate_count,
            }
        )


def trajectory_cluster_scan(
    obs: pd.DataFrame,
    config: dict[str, Any],
    method_statuses: list[dict[str, Any]] | None = None,
) -> pd.DataFrame:
    try:
        from sklearn.cluster import KMeans
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        _record_method_status(
            method_statuses,
            method="trajectory_cluster",
            status="skipped",
            reason="scikit_learn_not_available",
            candidate_count=0,
        )
        return pd.DataFrame()

    start_year = int(config.get("start_year", 1990))
    end_year = int(config.get("end_year", 2023))
    obs = filter_observations_for_analysis(obs, config)
    meta = _metadata_by_indicator(obs)
    pivot = _pivot_observations(obs)
    indicators = list(pivot.columns)

    def complete(frame: pd.DataFrame) -> pd.DataFrame:
        _record_method_status(
            method_statuses,
            method="trajectory_cluster",
            status="completed",
            reason="",
            candidate_count=int(len(frame)),
        )
        return frame

    changes = []
    for indicator in indicators:
        ch = _country_change(pivot, indicator, start_year, end_year)
        if ch.empty:
            continue
        ch = ch[["country_code", "country_name", "delta"]].rename(columns={"delta": indicator})
        changes.append(ch)
    if len(changes) < 4:
        return complete(pd.DataFrame())

    features = changes[0]
    for ch in changes[1:]:
        features = features.merge(ch, on=["country_code", "country_name"], how="outer")
    feature_cols = [c for c in features.columns if c not in {"country_code", "country_name"}]
    features = features.dropna(thresh=max(4, int(len(feature_cols) * 0.45)), subset=feature_cols)
    if len(features) < 25:
        return complete(pd.DataFrame())
    missing_rate = float(features[feature_cols].isna().mean().mean())
    matrix = features[feature_cols].fillna(features[feature_cols].median(numeric_only=True))
    matrix = matrix.loc[:, matrix.std(numeric_only=True) > 0]
    if matrix.shape[1] < 4:
        return complete(pd.DataFrame())

    scaled = StandardScaler().fit_transform(matrix)
    k = min(5, max(2, len(features) // 25))
    model = KMeans(n_clusters=k, random_state=7, n_init="auto")
    labels = model.fit_predict(scaled)
    features = features.assign(cluster=labels)
    scaled_df = pd.DataFrame(scaled, columns=matrix.columns)
    scaled_df["cluster"] = labels

    candidates: list[Candidate] = []
    for cluster_id, cluster_rows in features.groupby("cluster"):
        if len(cluster_rows) < 4:
            continue
        cluster_mean = scaled_df[scaled_df["cluster"] == cluster_id][matrix.columns].mean().sort_values(key=lambda s: s.abs(), ascending=False)
        distinctive = cluster_mean.head(5)
        themes = sorted({meta.get(ind, {}).get("theme", "unknown") for ind in distinctive.index})
        evidence = {
            "window": [start_year, end_year],
            "cluster_id": int(cluster_id),
            "cluster_size": int(len(cluster_rows)),
            "distinctive_indicator_changes_z": {k: round(float(v), 3) for k, v in distinctive.items()},
            "representative_countries": cluster_rows[["country_code", "country_name"]].head(12).to_dict(orient="records"),
        }
        n_years = end_year - start_year + 1
        missingness_flag, coverage_warning = _quality_flags(
            int(len(cluster_rows)),
            n_years,
            missing_rate,
            "cluster_small" if len(cluster_rows) < 25 else "",
        )
        evidence_country_codes = _country_codes(cluster_rows["country_code"], limit=12)
        title = "哪些国家形成了独特的多指标发展轨迹，且这种轨迹可能代表一种被低估的发展模式？"
        score = 0.35 + 0.20 * min(1.0, len(cluster_rows) / 25) + 0.25 * min(1.0, float(distinctive.abs().mean()) / 1.5) + 0.20 * min(1.0, len(themes) / 4)
        payload = {"type": "cluster", "cluster": int(cluster_id), "features": list(distinctive.index)}
        candidates.append(
            Candidate(
                candidate_id=_candidate_id(payload),
                candidate_type="trajectory_cluster",
                title_seed=title,
                method="K-means clustering on country-level indicator changes",
                score=round(float(score), 4),
                outcome_indicator=",".join(list(distinctive.index[:2])),
                driver_indicator=",".join(list(distinctive.index[2:])),
                themes=" × ".join(themes),
                n_obs=int(matrix.shape[0] * matrix.shape[1]),
                n_countries=int(len(cluster_rows)),
                year_min_used=start_year,
                year_max_used=end_year,
                n_obs_used=int(matrix.shape[0] * matrix.shape[1]),
                n_countries_used=int(len(cluster_rows)),
                n_years_used=n_years,
                driver_indicators=",".join(list(distinctive.index[2:])),
                missingness_flag=missingness_flag,
                coverage_warning=coverage_warning,
                evidence_country_codes=evidence_country_codes,
                evidence_year_range=f"{start_year}-{end_year}",
                evidence_json=json.dumps(evidence, ensure_ascii=False),
                caveats="Clusters are exploratory and sensitive to selected indicators, imputation, scaling, and k.",
            )
        )
    if not candidates:
        return complete(pd.DataFrame())
    return complete(pd.DataFrame([c.__dict__ for c in candidates]).sort_values("score", ascending=False))


def discover_candidates(
    obs: pd.DataFrame,
    config: dict[str, Any],
    method_statuses: list[dict[str, Any]] | None = None,
) -> pd.DataFrame:
    residual = residual_anomaly_scan(obs, config)
    _record_method_status(
        method_statuses,
        method="residual_anomaly",
        status="completed",
        reason="",
        candidate_count=int(len(residual)),
    )
    decoupling = decoupling_scan(obs, config)
    _record_method_status(
        method_statuses,
        method="decoupling",
        status="completed",
        reason="",
        candidate_count=int(len(decoupling)),
    )
    frames = [
        residual,
        decoupling,
        trajectory_cluster_scan(obs, config, method_statuses=method_statuses),
    ]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    out = out.drop_duplicates("candidate_id")
    out = out.sort_values("score", ascending=False)
    top_n = int(config.get("top_n_candidates", 30))
    return out.head(top_n).reset_index(drop=True)

"""Run the pre-specified v14 certainty-stability sensitivity families."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(PROJECT))

from scripts.phase22_validate_protocol import validate_protocol  # noqa: E402
from scripts.phase23_certainty_stability_analysis import (  # noqa: E402
    indicator_wide,
    membership_from_row,
    probability_column,
)
from topic_miner.advanced_methods import JOINT_STATE_ORDER, joint_state  # noqa: E402
from topic_miner.certainty_stability import (  # noqa: E402
    WindowMembership,
    bootstrap_window_membership,
    classify_fractional_change,
    deterministic_seed,
    empirical_claim_level,
    evidence_category,
    fit_window_trajectory,
    state_match_probability,
)


PACKAGE = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"
PROTOCOL_PATH = PACKAGE / "protocol/statistical_analysis_protocol.json"
ANALYSIS = PACKAGE / "analysis"
CHECKPOINTS = ANALYSIS / "sensitivity_checkpoints"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_inputs(protocol: dict) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    observations = pd.read_csv(PROJECT / protocol["inputs"]["observations"]["path"])
    countries = pd.read_csv(
        PROJECT / protocol["inputs"]["locked_country_set"]["path"]
    )[["country_code", "country_name", "region", "income_group"]]
    codes = countries.sort_values("country_code")["country_code"].tolist()
    years = np.arange(1990, 2024)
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
    return countries, wides


def profile_membership(
    protocol: dict,
    countries: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
    *,
    name: str,
    early_window: tuple[int, int],
    late_window: tuple[int, int],
    stable_fraction: float,
    bic_improvement: float,
    block_length: int,
    seed_offset: int = 0,
) -> pd.DataFrame:
    checkpoint = CHECKPOINTS / f"{name}.csv"
    if checkpoint.is_file():
        cached = pd.read_csv(checkpoint)
        if len(cached) == 138 and cached["country_code"].nunique() == 138:
            print(f"REUSE {name}", flush=True)
            return cached
    rows = []
    global_seed = int(protocol["global_random_seed"]) + seed_offset
    replicates = int(protocol["membership_bootstrap"]["replicates"])
    threshold = protocol["certainty_stability"]
    for country in countries.sort_values("country_code").itertuples():
        code = str(country.country_code)
        memberships: dict[str, WindowMembership] = {}
        for window_name, (start, end) in {
            "early": early_window,
            "late": late_window,
        }.items():
            years = np.arange(start, end + 1)
            carbon = wides["carbon"].loc[code, years].to_numpy(float)
            energy = wides["energy"].loc[code, years].to_numpy(float)
            memberships[window_name] = bootstrap_window_membership(
                years,
                carbon,
                energy,
                replicates=replicates,
                block_length=block_length,
                stable_fraction=stable_fraction,
                bic_improvement=bic_improvement,
                random_state=deterministic_seed(
                    global_seed, code, window_name
                ),
            )[2]
        early = memberships["early"]
        late = memberships["late"]
        stability = state_match_probability(early.probabilities, late.probabilities)
        category = evidence_category(
            early,
            late,
            stability,
            high_certainty=float(threshold["high_certainty_min"]),
            low_stability=float(threshold["low_stability_max"]),
            high_stability=float(threshold["high_stability_min"]),
        )
        row = {
            "profile": name,
            "country_code": code,
            "early_start": early_window[0],
            "early_end": early_window[1],
            "late_start": late_window[0],
            "late_end": late_window[1],
            "stable_fraction": stable_fraction,
            "bic_improvement": bic_improvement,
            "block_length": block_length,
            "early_state": early.deterministic_state,
            "early_certainty": early.assigned_probability,
            "early_modal_agreement": early.modal_agreement,
            "late_state": late.deterministic_state,
            "late_certainty": late.assigned_probability,
            "late_modal_agreement": late.modal_agreement,
            "temporal_stability_probability": stability,
            "hard_state_stable": early.deterministic_state
            == late.deterministic_state,
            "high_certainty_both_windows": (
                early.assigned_probability >= float(threshold["high_certainty_min"])
                and late.assigned_probability >= float(threshold["high_certainty_min"])
                and early.modal_agreement
                and late.modal_agreement
            ),
            "evidence_category": category,
        }
        for period, membership in memberships.items():
            for state, probability in membership.probabilities.items():
                row[f"{period}_{probability_column(state)}"] = probability
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_csv(checkpoint, index=False)
    print(f"DONE {name}", flush=True)
    return frame


def summarize_profile(
    name: str,
    frame: pd.DataFrame,
    primary_country: pd.DataFrame,
    *,
    high_certainty: float = 0.8,
    low_stability: float = 0.2,
    high_stability: float = 0.8,
) -> tuple[pd.DataFrame, dict[str, object]]:
    rows = []
    for record in frame.itertuples():
        early_probabilities = {
            state: float(getattr(record, f"early_{probability_column(state)}"))
            for state in JOINT_STATE_ORDER
        }
        late_probabilities = {
            state: float(getattr(record, f"late_{probability_column(state)}"))
            for state in JOINT_STATE_ORDER
        }
        early = WindowMembership(
            deterministic_state=record.early_state,
            assigned_probability=float(record.early_certainty),
            modal_state=max(early_probabilities, key=early_probabilities.get),
            modal_probability=max(early_probabilities.values()),
            normalized_entropy=0.0,
            probabilities=early_probabilities,
            replicates=1000,
            block_length=int(record.block_length),
        )
        late = WindowMembership(
            deterministic_state=record.late_state,
            assigned_probability=float(record.late_certainty),
            modal_state=max(late_probabilities, key=late_probabilities.get),
            modal_probability=max(late_probabilities.values()),
            normalized_entropy=0.0,
            probabilities=late_probabilities,
            replicates=1000,
            block_length=int(record.block_length),
        )
        stability = float(record.temporal_stability_probability)
        category = evidence_category(
            early,
            late,
            stability,
            high_certainty=high_certainty,
            low_stability=low_stability,
            high_stability=high_stability,
        )
        rows.append(
            {
                **record._asdict(),
                "derived_high_certainty_threshold": high_certainty,
                "derived_low_stability_threshold": low_stability,
                "derived_high_stability_threshold": high_stability,
                "derived_evidence_category": category,
                "derived_high_certainty_both": (
                    early.assigned_probability >= high_certainty
                    and late.assigned_probability >= high_certainty
                    and early.modal_agreement
                    and late.modal_agreement
                ),
            }
        )
    derived = pd.DataFrame(rows)
    high = derived[derived["derived_high_certainty_both"]]
    transition = high[high["early_state"] != high["late_state"]]
    strict = derived[
        derived["derived_evidence_category"].eq("HIGH_CERTAINTY_LOW_STABILITY")
    ]
    merged = derived.merge(
        primary_country[["country_code", "early_state", "late_state"]],
        on="country_code",
        suffixes=("", "_primary"),
        validate="one_to_one",
    )
    summary = {
        "profile": name,
        "countries": len(derived),
        "high_certainty_both_n": len(high),
        "different_state_high_certainty_n": len(transition),
        "different_state_high_certainty_percent": (
            len(transition) / len(high) * 100 if len(high) else np.nan
        ),
        "high_certainty_low_stability_n": len(strict),
        "claim_level": empirical_claim_level(len(strict), len(high)),
        "hard_early_late_agreement_percent": derived["hard_state_stable"].mean()
        * 100,
        "median_temporal_stability_probability": derived[
            "temporal_stability_probability"
        ].median(),
        "early_label_agreement_with_primary_percent": (
            merged["early_state"] == merged["early_state_primary"]
        ).mean()
        * 100,
        "late_label_agreement_with_primary_percent": (
            merged["late_state"] == merged["late_state_primary"]
        ).mean()
        * 100,
        "high_certainty_threshold": high_certainty,
        "low_stability_threshold": low_stability,
        "high_stability_threshold": high_stability,
    }
    return derived, summary


def deterministic_state(
    years: np.ndarray,
    values: np.ndarray,
    method: str,
    stable_fraction: float,
    bic_improvement: float = 6.0,
) -> str:
    if method == "segmented":
        change = fit_window_trajectory(
            years,
            values,
            stable_fraction=stable_fraction,
            bic_improvement=bic_improvement,
        ).fitted_fraction_change
    elif method == "endpoint":
        change = values[-1] / values[0] - 1
    elif method == "five_year_mean":
        change = values[-5:].mean() / values[:5].mean() - 1
    elif method == "theil_sen":
        slope = float(stats.theilslopes(np.log(values), years).slope)
        change = float(np.expm1(slope * (years[-1] - years[0])))
    else:
        raise ValueError(f"Unknown method: {method}")
    return classify_fractional_change(change, stable_fraction)


def deterministic_sensitivities(
    protocol: dict,
    countries: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
    primary_country: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    variants = [
        ("endpoint", "endpoint", 6.0),
        ("five_year_mean", "five_year_mean", 6.0),
        ("theil_sen", "theil_sen", 6.0),
        ("segmented_bic_2", "segmented", 2.0),
        ("segmented_bic_10", "segmented", 10.0),
    ]
    rows = []
    primary = primary_country.set_index("country_code")
    stable_fraction = float(protocol["trajectory"]["stable_fraction"])
    for variant, method, bic in variants:
        for country in countries.sort_values("country_code").itertuples():
            code = str(country.country_code)
            labels = {}
            for period in ["early", "late"]:
                start, end = protocol["windows"][period]
                years = np.arange(start, end + 1)
                carbon = deterministic_state(
                    years,
                    wides["carbon"].loc[code, years].to_numpy(float),
                    method,
                    stable_fraction,
                    bic,
                )
                energy = deterministic_state(
                    years,
                    wides["energy"].loc[code, years].to_numpy(float),
                    method,
                    stable_fraction,
                    bic,
                )
                labels[period] = joint_state(carbon, energy)
            rows.append(
                {
                    "variant": variant,
                    "country_code": code,
                    "early_state": labels["early"],
                    "late_state": labels["late"],
                    "hard_state_stable": labels["early"] == labels["late"],
                    "early_agrees_primary": labels["early"]
                    == primary.loc[code, "early_state"],
                    "late_agrees_primary": labels["late"]
                    == primary.loc[code, "late_state"],
                }
            )
    frame = pd.DataFrame(rows)
    summary = (
        frame.groupby("variant", as_index=False)
        .agg(
            countries=("country_code", "size"),
            hard_early_late_agreement_percent=(
                "hard_state_stable",
                lambda x: x.mean() * 100,
            ),
            early_label_agreement_with_primary_percent=(
                "early_agrees_primary",
                lambda x: x.mean() * 100,
            ),
            late_label_agreement_with_primary_percent=(
                "late_agrees_primary",
                lambda x: x.mean() * 100,
            ),
        )
    )
    return frame, summary


def rolling_window_analysis(
    protocol: dict,
    countries: pd.DataFrame,
    wides: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    stable_fraction = float(protocol["trajectory"]["stable_fraction"])
    bic = float(protocol["trajectory"]["required_bic_improvement"])
    for start in range(1990, 2008):
        end = start + 16
        years = np.arange(start, end + 1)
        for country in countries.sort_values("country_code").itertuples():
            code = str(country.country_code)
            carbon = fit_window_trajectory(
                years,
                wides["carbon"].loc[code, years].to_numpy(float),
                stable_fraction=stable_fraction,
                bic_improvement=bic,
            ).state
            energy = fit_window_trajectory(
                years,
                wides["energy"].loc[code, years].to_numpy(float),
                stable_fraction=stable_fraction,
                bic_improvement=bic,
            ).state
            rows.append(
                {
                    "country_code": code,
                    "start_year": start,
                    "end_year": end,
                    "joint_state": joint_state(carbon, energy),
                }
            )
    frame = pd.DataFrame(rows).sort_values(["country_code", "start_year"])
    summary_rows = []
    for code, group in frame.groupby("country_code"):
        counts = group["joint_state"].value_counts()
        adjacent = group["joint_state"].ne(group["joint_state"].shift()).sum() - 1
        summary_rows.append(
            {
                "country_code": code,
                "rolling_windows": len(group),
                "unique_joint_states": group["joint_state"].nunique(),
                "dominant_state": counts.index[0],
                "dominant_state_fraction": counts.iloc[0] / len(group),
                "adjacent_window_state_changes": int(adjacent),
            }
        )
    return frame, pd.DataFrame(summary_rows)


def main() -> None:
    lock = validate_protocol()
    protocol = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    countries, wides = load_inputs(protocol)
    window_states = pd.read_csv(ANALYSIS / "window_state_membership.csv")
    primary_country = pd.read_csv(ANALYSIS / "country_certainty_stability.csv")

    settings = [
        {
            "name": "stable_band_0_025",
            "stable_fraction": 0.025,
        },
        {"name": "stable_band_0_10", "stable_fraction": 0.10},
        {"name": "block_length_3", "block_length": 3},
        {"name": "block_length_5", "block_length": 5},
        {"name": "bic_improvement_2", "bic_improvement": 2.0},
        {"name": "bic_improvement_10", "bic_improvement": 10.0},
        {"name": "independent_seed", "seed_offset": 99173},
        {
            "name": "washout_windows",
            "early_window": (1990, 2004),
            "late_window": (2009, 2023),
        },
        {
            "name": "pre_pandemic_windows",
            "early_window": (1990, 2004),
            "late_window": (2005, 2019),
        },
    ]
    default_early = tuple(protocol["windows"]["early"])
    default_late = tuple(protocol["windows"]["late"])
    profile_frames = []
    summary_rows = []
    for setting in settings:
        frame = profile_membership(
            protocol,
            countries,
            wides,
            name=setting["name"],
            early_window=setting.get("early_window", default_early),
            late_window=setting.get("late_window", default_late),
            stable_fraction=float(
                setting.get("stable_fraction", protocol["trajectory"]["stable_fraction"])
            ),
            bic_improvement=float(
                setting.get(
                    "bic_improvement",
                    protocol["trajectory"]["required_bic_improvement"],
                )
            ),
            block_length=int(
                setting.get(
                    "block_length", protocol["membership_bootstrap"]["block_length"]
                )
            ),
            seed_offset=int(setting.get("seed_offset", 0)),
        )
        derived, summary = summarize_profile(
            setting["name"], frame, primary_country
        )
        profile_frames.append(derived)
        summary_rows.append(summary)

    primary_rows = []
    indexed = window_states.set_index(["country_code", "window"])
    for code in sorted(primary_country["country_code"]):
        early = membership_from_row(indexed.loc[(code, "early")], protocol)
        late = membership_from_row(indexed.loc[(code, "late")], protocol)
        stability = state_match_probability(early.probabilities, late.probabilities)
        row = {
            "profile": "primary_membership",
            "country_code": code,
            "early_state": early.deterministic_state,
            "early_certainty": early.assigned_probability,
            "late_state": late.deterministic_state,
            "late_certainty": late.assigned_probability,
            "temporal_stability_probability": stability,
            "hard_state_stable": early.deterministic_state
            == late.deterministic_state,
            "block_length": protocol["membership_bootstrap"]["block_length"],
        }
        for period, membership in [("early", early), ("late", late)]:
            for state, probability in membership.probabilities.items():
                row[f"{period}_{probability_column(state)}"] = probability
        primary_rows.append(row)
    primary_membership = pd.DataFrame(primary_rows)

    threshold_settings = [
        ("high_certainty_0_70", 0.70, 0.20, 0.80),
        ("high_certainty_0_90", 0.90, 0.20, 0.80),
        ("low_stability_0_10", 0.80, 0.10, 0.80),
        ("low_stability_0_30", 0.80, 0.30, 0.80),
        ("high_stability_0_70", 0.80, 0.20, 0.70),
        ("high_stability_0_90", 0.80, 0.20, 0.90),
    ]
    threshold_frames = []
    for name, high_certainty, low_stability, high_stability in threshold_settings:
        derived, summary = summarize_profile(
            name,
            primary_membership,
            primary_country,
            high_certainty=high_certainty,
            low_stability=low_stability,
            high_stability=high_stability,
        )
        threshold_frames.append(derived)
        summary_rows.append(summary)

    deterministic, deterministic_summary = deterministic_sensitivities(
        protocol, countries, wides, primary_country
    )
    rolling, rolling_summary = rolling_window_analysis(protocol, countries, wides)

    outputs = {
        "sensitivity_country.csv": pd.concat(profile_frames, ignore_index=True),
        "threshold_sensitivity_country.csv": pd.concat(
            threshold_frames, ignore_index=True
        ),
        "sensitivity_summary.csv": pd.DataFrame(summary_rows),
        "deterministic_estimator_sensitivity.csv": deterministic,
        "deterministic_estimator_sensitivity_summary.csv": deterministic_summary,
        "rolling_window_states.csv": rolling,
        "rolling_window_summary.csv": rolling_summary,
    }
    output_hashes = {}
    for name, frame in outputs.items():
        path = ANALYSIS / name
        frame.to_csv(path, index=False)
        output_hashes[name] = sha256(path)
    manifest = {
        "schema_version": "1.0",
        "status": "PASS",
        "protocol_sha256": lock["protocol_sha256"],
        "checkpoint_profiles": [setting["name"] for setting in settings],
        "output_hashes": output_hashes,
    }
    manifest_path = ANALYSIS / "sensitivity_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": "PASS",
                "bootstrap_profiles": len(settings),
                "threshold_profiles": len(threshold_settings),
                "deterministic_profiles": deterministic["variant"].nunique(),
                "rolling_rows": len(rolling),
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()

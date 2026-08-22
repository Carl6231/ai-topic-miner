"""Build the locked, local-only DHS child analysis dataset."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from topic_miner.config import load_yaml
from topic_miner.dhs_cross_scale import (
    DHSCrossScaleError,
    _labeled_categories,
    _reader_metadata,
    build_exposure_state,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def recode_recent_diarrhoea(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    outcome = pd.Series(np.nan, index=values.index, dtype="float64")
    outcome.loc[numeric.eq(0)] = 0
    outcome.loc[numeric.isin([1, 2])] = 1
    return outcome


def recode_strict_ari(frame: pd.DataFrame) -> pd.Series:
    outcome = pd.Series(np.nan, index=frame.index, dtype="float64")
    if "h31c" not in frame:
        return outcome
    cough = pd.to_numeric(frame["h31"], errors="coerce")
    rapid = pd.to_numeric(frame["h31b"], errors="coerce")
    chest = pd.to_numeric(frame["h31c"], errors="coerce")
    outcome.loc[cough.eq(0)] = 0
    cough_present = cough.isin([1, 2])
    outcome.loc[cough_present & rapid.eq(0)] = 0
    outcome.loc[cough_present & rapid.eq(1) & chest.isin([2, 6])] = 0
    outcome.loc[cough_present & rapid.eq(1) & chest.isin([1, 3])] = 1
    return outcome


def encode_double_gap(states: pd.Series) -> pd.Series:
    return pd.Series(
        np.where(
            states.eq("unknown") | states.isna(),
            np.nan,
            states.eq("double_gap").astype(int),
        ),
        index=states.index,
        dtype="float64",
    )


def build_non_infrastructure_asset_score(
    frame: pd.DataFrame,
    asset_variables: list[str],
    minimum_observed_items: int,
) -> pd.DataFrame:
    items = pd.DataFrame(
        {
            variable: pd.to_numeric(frame[variable], errors="coerce").where(
                pd.to_numeric(frame[variable], errors="coerce").isin([0, 1])
            )
            for variable in asset_variables
        }
    )
    observed = items.notna().sum(axis=1)
    score = items.mean(axis=1).where(observed.ge(minimum_observed_items))
    standard_deviation = float(score.std(skipna=True))
    if not np.isfinite(standard_deviation) or standard_deviation == 0:
        standardized = pd.Series(np.nan, index=frame.index, dtype="float64")
    else:
        standardized = (score - float(score.mean(skipna=True))) / standard_deviation
    return pd.DataFrame(
        {
            "asset_items_observed": observed,
            "asset_score": score,
            "asset_score_z": standardized,
        }
    )


def _age_group(values: pd.Series) -> pd.Series:
    return pd.cut(
        values,
        bins=[-1, 5, 11, 23, 35, 47, 59],
        labels=["0-5", "6-11", "12-23", "24-35", "36-47", "48-59"],
    ).astype("object")


def _maternal_age_group(values: pd.Series) -> pd.Series:
    return pd.cut(
        values,
        bins=[14, 19, 24, 29, 34, 39, 49],
        labels=["15-19", "20-24", "25-29", "30-34", "35-39", "40-49"],
    ).astype("object")


def _birth_order_group(values: pd.Series) -> pd.Series:
    output = pd.Series(np.nan, index=values.index, dtype="object")
    output.loc[values.eq(1)] = "1"
    output.loc[values.between(2, 3)] = "2-3"
    output.loc[values.ge(4)] = "4+"
    return output


def _broad_water_specification(
    strict_specification: dict[str, Any],
) -> dict[str, Any]:
    return {
        "order": strict_specification["order"],
        "exclude": strict_specification["exclude"],
        "unimproved": strict_specification["unimproved"],
        "improved": (
            strict_specification["improved"]
            + strict_specification.get("broad_improved", [])
        ),
        "ambiguous": strict_specification.get("ambiguous", []),
    }


def _safe_rate(numerator: pd.Series, denominator: pd.Series) -> float:
    denominator_sum = float(denominator.sum())
    return (
        float(numerator.sum()) / denominator_sum
        if denominator_sum > 0
        else float("nan")
    )


def build_dhs_analysis_data(
    config_path: Path,
    dta_inventory_path: Path,
    restricted_output_path: Path,
    report_dir: Path,
) -> dict[str, Any]:
    config = load_yaml(config_path)
    inventory = pd.read_csv(dta_inventory_path)
    inventory = inventory[
        inventory["file_type_code"].eq(config["scope"]["primary_recode"])
    ].sort_values(["country_code", "survey_year"])
    if len(inventory) != 16:
        raise DHSCrossScaleError(f"Expected 16 KR files, found {len(inventory)}")

    variable_spec = config["variables"]
    required = set(
        variable_spec["keys"]
        + variable_spec["survey_design"]
        + variable_spec["eligibility"]
        + list(variable_spec["outcomes"].values())
        + list(variable_spec["exposures"].values())
        + list(variable_spec["covariates"].values())
        + variable_spec["asset_variables"]
    )
    always_required = required - {"h31c", "v190"}
    harmonized_frames: list[pd.DataFrame] = []

    for inventory_row in inventory.to_dict(orient="records"):
        path = Path(inventory_row["extracted_path"])
        available, label_sets, value_labels = _reader_metadata(path)
        missing = sorted(always_required - available)
        if missing:
            raise DHSCrossScaleError(
                f"{inventory_row['survey_id']} is missing required variables: {missing}"
            )
        frame = pd.read_stata(
            path,
            columns=sorted(required & available),
            convert_categoricals=False,
            preserve_dtypes=False,
        )
        categories: dict[str, pd.Series] = {}
        for variable, coding_key in (
            ("v113", "water_source"),
            ("v116", "sanitation"),
            ("v161", "cooking_fuel"),
        ):
            categories[variable], _ = _labeled_categories(
                frame[variable],
                variable,
                label_sets,
                value_labels,
                config["coding"][coding_key],
            )
        broad_water, _ = _labeled_categories(
            frame["v113"],
            "v113",
            label_sets,
            value_labels,
            _broad_water_specification(config["coding"]["water_source"]),
        )
        strict_exposure = build_exposure_state(
            frame,
            categories["v113"],
            categories["v116"],
            categories["v161"],
            water_time_max=int(
                config["analysis"]["exposure"]["water_basic_time_max_minutes"]
            ),
            water_on_premises_code=int(
                config["analysis"]["exposure"]["water_on_premises_code"]
            ),
        )
        broad_exposure = build_exposure_state(
            frame,
            broad_water,
            categories["v116"],
            categories["v161"],
            water_time_max=int(
                config["analysis"]["exposure"]["water_basic_time_max_minutes"]
            ),
            water_on_premises_code=int(
                config["analysis"]["exposure"]["water_on_premises_code"]
            ),
        )
        age_months = pd.to_numeric(frame["v008"], errors="coerce") - pd.to_numeric(
            frame["b3"], errors="coerce"
        )
        eligible = pd.to_numeric(frame["b5"], errors="coerce").eq(1) & age_months.between(
            0, 59
        )
        source = frame.loc[eligible].copy()
        strict_exposure = strict_exposure.loc[eligible]
        broad_exposure = broad_exposure.loc[eligible]
        age_months = age_months.loc[eligible]
        asset = build_non_infrastructure_asset_score(
            source,
            variable_spec["asset_variables"],
            int(
                config["analysis"]["primary_model"][
                    "asset_score_minimum_observed_items"
                ]
            ),
        )
        diarrhoea = recode_recent_diarrhoea(source["h11"])
        ari = recode_strict_ari(source)
        child_sex = pd.to_numeric(source["b4"], errors="coerce").where(
            pd.to_numeric(source["b4"], errors="coerce").isin([1, 2])
        )
        maternal_age = pd.to_numeric(source["v012"], errors="coerce").where(
            pd.to_numeric(source["v012"], errors="coerce").between(15, 49)
        )
        maternal_education = pd.to_numeric(
            source["v106"], errors="coerce"
        ).where(pd.to_numeric(source["v106"], errors="coerce").isin([0, 1, 2, 3]))
        residence = pd.to_numeric(source["v025"], errors="coerce").where(
            pd.to_numeric(source["v025"], errors="coerce").isin([1, 2])
        )
        birth_order = pd.to_numeric(source["bord"], errors="coerce").where(
            pd.to_numeric(source["bord"], errors="coerce").ge(1)
        )
        wealth = (
            pd.to_numeric(source["v190"], errors="coerce").where(
                pd.to_numeric(source["v190"], errors="coerce").isin([1, 2, 3, 4, 5])
            )
            if "v190" in source
            else pd.Series(np.nan, index=source.index, dtype="float64")
        )
        output = pd.DataFrame(index=source.index)
        output["country_code"] = inventory_row["country_code"]
        output["country_iso3"] = config["scope"]["countries"][
            inventory_row["country_code"]
        ]
        output["survey_year"] = int(inventory_row["survey_year"])
        output["survey_id"] = inventory_row["survey_id"]
        for variable in variable_spec["keys"] + variable_spec["survey_design"]:
            output[variable] = pd.to_numeric(source[variable], errors="coerce")
        output["case_id"] = (
            output["survey_id"].astype(str)
            + ":"
            + output["v001"].astype("Int64").astype(str)
            + ":"
            + output["v002"].astype("Int64").astype(str)
            + ":"
            + output["v003"].astype("Int64").astype(str)
        )
        output["survey_weight"] = pd.to_numeric(
            source["v005"], errors="coerce"
        ) / 1_000_000
        output["child_age_months"] = age_months
        output["child_age_group"] = _age_group(age_months)
        output["recent_diarrhoea"] = diarrhoea
        output["strict_ari_symptom"] = ari
        output["water_category_strict"] = categories["v113"].loc[eligible]
        output["water_category_broad"] = broad_water.loc[eligible]
        output["sanitation_category_strict"] = categories["v116"].loc[eligible]
        output["fuel_category_strict"] = categories["v161"].loc[eligible]
        for column in strict_exposure:
            output[f"{column}_strict"] = strict_exposure[column]
        output["infrastructure_state_broad_water"] = broad_exposure[
            "infrastructure_state"
        ]
        output["double_gap_strict"] = encode_double_gap(
            output["infrastructure_state_strict"]
        )
        output["double_gap_broad_water"] = encode_double_gap(
            output["infrastructure_state_broad_water"]
        )
        output["child_sex"] = child_sex
        output["maternal_age"] = maternal_age
        output["maternal_age_group"] = _maternal_age_group(maternal_age)
        output["maternal_education"] = maternal_education
        output["residence"] = residence
        output["birth_order"] = birth_order
        output["birth_order_group"] = _birth_order_group(birth_order)
        output["wealth_quintile"] = wealth
        output = pd.concat([output, asset], axis=1)
        output["strict_analysis_ready"] = (
            output["recent_diarrhoea"].notna()
            & output["infrastructure_state_strict"].ne("unknown")
        )
        output["broad_water_analysis_ready"] = (
            output["recent_diarrhoea"].notna()
            & output["infrastructure_state_broad_water"].ne("unknown")
        )
        output["primary_covariates_complete"] = output[
            [
                "child_age_group",
                "child_sex",
                "maternal_age_group",
                "maternal_education",
                "residence",
                "birth_order_group",
                "asset_score_z",
            ]
        ].notna().all(axis=1)
        harmonized_frames.append(output.reset_index(drop=True))

    harmonized = pd.concat(harmonized_frames, ignore_index=True)
    minimum_group = int(
        config["analysis"]["primary_model"]["minimum_exposure_group_count"]
    )
    gate_rows = []
    for survey_id, survey in harmonized.groupby("survey_id", sort=True):
        ready = survey["strict_analysis_ready"]
        double_count = int((ready & survey["double_gap_strict"].eq(1)).sum())
        non_double_count = int(
            (ready & survey["double_gap_strict"].eq(0)).sum()
        )
        asset_valid_proportion = float(survey["asset_score_z"].notna().mean())
        asset_feasible = bool(
            asset_valid_proportion
            >= float(
                config["analysis"]["primary_model"][
                    "asset_score_minimum_valid_proportion"
                ]
            )
            and survey["asset_score_z"].nunique(dropna=True) > 1
        )
        primary_gate = (
            double_count >= minimum_group
            and non_double_count >= minimum_group
            and asset_feasible
        )
        harmonized.loc[
            harmonized["survey_id"].eq(survey_id), "survey_primary_gate"
        ] = primary_gate
        gate_rows.append(
            {
                "survey_id": survey_id,
                "country_code": survey["country_code"].iloc[0],
                "survey_year": int(survey["survey_year"].iloc[0]),
                "eligible_count": len(survey),
                "strict_analysis_ready_count": int(ready.sum()),
                "double_gap_count": double_count,
                "non_double_gap_count": non_double_count,
                "asset_score_valid_proportion": asset_valid_proportion,
                "asset_score_feasible": asset_feasible,
                "primary_gate": primary_gate,
            }
        )
    harmonized["survey_primary_gate"] = harmonized[
        "survey_primary_gate"
    ].astype(bool)
    harmonized["primary_analysis_row"] = (
        harmonized["strict_analysis_ready"]
        & harmonized["primary_covariates_complete"]
        & harmonized["survey_primary_gate"]
    )

    restricted_output_path.parent.mkdir(parents=True, exist_ok=True)
    restricted_output_path.parent.chmod(0o700)
    harmonized.to_csv(
        restricted_output_path,
        index=False,
        compression="gzip",
    )
    restricted_output_path.chmod(0o600)

    report_dir.mkdir(parents=True, exist_ok=True)
    gates_path = report_dir / "survey_inclusion_gates.csv"
    missingness_path = report_dir / "missingness_by_survey.csv"
    design_path = report_dir / "survey_design_diagnostics.csv"
    pd.DataFrame(gate_rows).to_csv(gates_path, index=False)

    missingness_rows = []
    fields = [
        "recent_diarrhoea",
        "strict_ari_symptom",
        "infrastructure_state_strict",
        "infrastructure_state_broad_water",
        "child_sex",
        "maternal_age_group",
        "maternal_education",
        "residence",
        "birth_order_group",
        "asset_score_z",
        "wealth_quintile",
    ]
    for survey_id, survey in harmonized.groupby("survey_id", sort=True):
        for field in fields:
            if field.startswith("infrastructure_state"):
                missing = survey[field].eq("unknown")
            else:
                missing = survey[field].isna()
            missingness_rows.append(
                {
                    "survey_id": survey_id,
                    "country_code": survey["country_code"].iloc[0],
                    "survey_year": int(survey["survey_year"].iloc[0]),
                    "field": field,
                    "eligible_count": len(survey),
                    "missing_count": int(missing.sum()),
                    "missing_proportion": float(missing.mean()),
                }
            )
    pd.DataFrame(missingness_rows).to_csv(missingness_path, index=False)

    design_rows = []
    for survey_id, survey in harmonized.groupby("survey_id", sort=True):
        primary = survey.loc[survey["primary_analysis_row"]]
        psu_by_stratum = (
            primary.groupby("v022", dropna=False)["v021"].nunique()
            if not primary.empty
            else pd.Series(dtype="int64")
        )
        design_rows.append(
            {
                "survey_id": survey_id,
                "country_code": survey["country_code"].iloc[0],
                "survey_year": int(survey["survey_year"].iloc[0]),
                "primary_analysis_count": len(primary),
                "psu_count": int(primary["v021"].nunique()),
                "strata_count": int(primary["v022"].nunique()),
                "single_psu_strata_count": int(psu_by_stratum.eq(1).sum()),
                "missing_psu_count": int(primary["v021"].isna().sum()),
                "missing_strata_count": int(primary["v022"].isna().sum()),
                "nonpositive_weight_count": int(
                    primary["survey_weight"].le(0).sum()
                ),
                "weight_min": (
                    float(primary["survey_weight"].min())
                    if not primary.empty
                    else float("nan")
                ),
                "weight_max": (
                    float(primary["survey_weight"].max())
                    if not primary.empty
                    else float("nan")
                ),
            }
        )
    pd.DataFrame(design_rows).to_csv(design_path, index=False)

    gates = pd.DataFrame(gate_rows)
    design = pd.DataFrame(design_rows)
    status = "PASS_DHS_ANALYTIC_DATA_LOCK"
    if (
        len(harmonized) != 124329
        or int(gates["primary_gate"].sum()) != 15
        or int(harmonized["strict_analysis_ready"].sum()) != 113291
        or int(harmonized["primary_analysis_row"].sum()) == 0
        or int(design["missing_psu_count"].sum()) != 0
        or int(design["missing_strata_count"].sum()) != 0
        or int(design["nonpositive_weight_count"].sum()) != 0
    ):
        status = "FAIL_DHS_ANALYTIC_DATA_LOCK"
    manifest = {
        "status": status,
        "generated_at_utc": _utc_now(),
        "claim_boundary": config["project"]["claim_boundary"],
        "restricted_output": str(restricted_output_path),
        "eligible_count": len(harmonized),
        "strict_analysis_ready_count": int(
            harmonized["strict_analysis_ready"].sum()
        ),
        "broad_water_analysis_ready_count": int(
            harmonized["broad_water_analysis_ready"].sum()
        ),
        "primary_analysis_count": int(
            harmonized["primary_analysis_row"].sum()
        ),
        "primary_gate_surveys": int(gates["primary_gate"].sum()),
        "strict_ari_nonmissing_count": int(
            harmonized["strict_ari_symptom"].notna().sum()
        ),
        "single_psu_strata_count": int(
            design["single_psu_strata_count"].sum()
        ),
        "exposure_outcome_coefficients_estimated": False,
        "outputs": {
            "survey_inclusion_gates": str(gates_path),
            "missingness_by_survey": str(missingness_path),
            "survey_design_diagnostics": str(design_path),
        },
        "hashes": {
            "config_sha256": _sha256(config_path),
            "dta_inventory_sha256": _sha256(dta_inventory_path),
            "restricted_output_sha256": _sha256(restricted_output_path),
            "survey_inclusion_gates_sha256": _sha256(gates_path),
            "missingness_by_survey_sha256": _sha256(missingness_path),
            "survey_design_diagnostics_sha256": _sha256(design_path),
        },
    }
    manifest_path = report_dir / "analytic_data_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if status != "PASS_DHS_ANALYTIC_DATA_LOCK":
        raise DHSCrossScaleError(json.dumps(manifest, indent=2))
    return manifest

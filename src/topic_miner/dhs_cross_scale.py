from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pandas.io.stata import StataReader

from topic_miner.config import load_yaml


class DHSCrossScaleError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_label(label: str, specification: dict[str, Any]) -> str:
    normalized = " ".join(str(label).lower().split())
    for category in specification["order"]:
        patterns = specification.get(category, [])
        if any(str(pattern).lower() in normalized for pattern in patterns):
            return category
    return "ambiguous"


def _reader_metadata(
    path: Path,
) -> tuple[set[str], dict[str, str], dict[str, dict[Any, str]]]:
    with StataReader(path, convert_categoricals=False) as reader:
        reader.variable_labels()
        label_set_by_variable = dict(zip(reader._varlist, reader._lbllist))
        value_labels = reader.value_labels()
        return set(reader._varlist), label_set_by_variable, value_labels


def _labeled_categories(
    values: pd.Series,
    variable: str,
    label_set_by_variable: dict[str, str],
    value_labels: dict[str, dict[Any, str]],
    specification: dict[str, Any],
) -> tuple[pd.Series, list[dict[str, Any]]]:
    label_set = label_set_by_variable.get(variable, "")
    mapping = value_labels.get(label_set, {})
    category_by_value = {
        float(value): classify_label(str(label), specification)
        for value, label in mapping.items()
    }
    categories = pd.to_numeric(values, errors="coerce").map(category_by_value)
    categories = categories.fillna("unlabeled")
    audit_rows = [
        {
            "variable_name": variable,
            "numeric_code": float(value),
            "value_label": str(label),
            "assigned_category": category_by_value[float(value)],
        }
        for value, label in sorted(mapping.items(), key=lambda item: float(item[0]))
    ]
    return categories, audit_rows


def _component_state(
    source_category: pd.Series,
    auxiliary: pd.Series,
    adequate_source: str,
    gap_source: str,
    adequate_auxiliary: Any,
    gap_auxiliary: Any,
) -> pd.Series:
    state = pd.Series("unknown", index=source_category.index, dtype="object")
    state.loc[
        source_category.eq(adequate_source) & adequate_auxiliary(auxiliary)
    ] = "adequate"
    state.loc[
        source_category.eq(gap_source) | gap_auxiliary(auxiliary)
    ] = "gap"
    return state


def build_exposure_state(
    frame: pd.DataFrame,
    water_category: pd.Series,
    sanitation_category: pd.Series,
    fuel_category: pd.Series,
    water_time_max: int,
    water_on_premises_code: int,
) -> pd.DataFrame:
    water_time = pd.to_numeric(frame["v115"], errors="coerce")
    shared_toilet = pd.to_numeric(frame["v160"], errors="coerce")
    electricity = pd.to_numeric(frame["v119"], errors="coerce")
    water = _component_state(
        water_category,
        water_time,
        adequate_source="improved",
        gap_source="unimproved",
        adequate_auxiliary=lambda value: value.between(0, water_time_max)
        | value.eq(water_on_premises_code),
        gap_auxiliary=lambda value: pd.Series(False, index=value.index),
    )
    water.loc[
        water_category.eq("improved")
        & water_time.gt(water_time_max)
        & water_time.lt(water_on_premises_code)
    ] = "gap"
    sanitation = _component_state(
        sanitation_category,
        shared_toilet,
        adequate_source="improved",
        gap_source="unimproved",
        adequate_auxiliary=lambda value: value.eq(0),
        gap_auxiliary=lambda value: value.eq(1),
    )
    wash = pd.Series("unknown", index=frame.index, dtype="object")
    wash.loc[water.eq("adequate") & sanitation.eq("adequate")] = "adequate"
    wash.loc[water.eq("gap") | sanitation.eq("gap")] = "gap"
    energy = _component_state(
        fuel_category,
        electricity,
        adequate_source="clean",
        gap_source="polluting",
        adequate_auxiliary=lambda value: value.eq(1),
        gap_auxiliary=lambda value: value.eq(0),
    )
    state = pd.Series("unknown", index=frame.index, dtype="object")
    state.loc[wash.eq("adequate") & energy.eq("adequate")] = "adequate"
    state.loc[wash.eq("gap") & energy.eq("adequate")] = "wash_only_gap"
    state.loc[wash.eq("adequate") & energy.eq("gap")] = "energy_only_gap"
    state.loc[wash.eq("gap") & energy.eq("gap")] = "double_gap"
    return pd.DataFrame(
        {
            "water_state": water,
            "sanitation_state": sanitation,
            "wash_state": wash,
            "energy_state": energy,
            "infrastructure_state": state,
        }
    )


def audit_dhs_harmonization(
    config_path: Path,
    dta_inventory_path: Path,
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
    output_rows: list[dict[str, Any]] = []
    availability_rows: list[dict[str, Any]] = []
    classification_rows: list[dict[str, Any]] = []
    expected_states = [
        "adequate",
        "wash_only_gap",
        "energy_only_gap",
        "double_gap",
    ]

    for inventory_row in inventory.to_dict(orient="records"):
        path = Path(inventory_row["extracted_path"])
        available, label_sets, value_labels = _reader_metadata(path)
        missing_always = sorted(always_required - available)
        if missing_always:
            raise DHSCrossScaleError(
                f"{inventory_row['survey_id']} is missing required variables: "
                f"{missing_always}"
            )
        for variable in sorted(required):
            availability_rows.append(
                {
                    "country_code": inventory_row["country_code"],
                    "survey_year": int(inventory_row["survey_year"]),
                    "survey_id": inventory_row["survey_id"],
                    "variable_name": variable,
                    "available": variable in available,
                }
            )
        columns = sorted(required & available)
        frame = pd.read_stata(
            path,
            columns=columns,
            convert_categoricals=False,
            preserve_dtypes=False,
        )
        survey_classification_rows: list[dict[str, Any]] = []
        categorized: dict[str, pd.Series] = {}
        for variable, coding_key in (
            ("v113", "water_source"),
            ("v116", "sanitation"),
            ("v161", "cooking_fuel"),
        ):
            category, rows = _labeled_categories(
                frame[variable],
                variable,
                label_sets,
                value_labels,
                config["coding"][coding_key],
            )
            categorized[variable] = category
            for row in rows:
                survey_classification_rows.append(
                    {
                        "country_code": inventory_row["country_code"],
                        "survey_year": int(inventory_row["survey_year"]),
                        "survey_id": inventory_row["survey_id"],
                        **row,
                    }
                )
        classification_rows.extend(survey_classification_rows)
        exposure = build_exposure_state(
            frame,
            categorized["v113"],
            categorized["v116"],
            categorized["v161"],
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
        diarrhoea_valid = eligible & pd.to_numeric(
            frame["h11"], errors="coerce"
        ).isin([0, 1, 2])
        ari_loose_valid = eligible & pd.to_numeric(
            frame["h31"], errors="coerce"
        ).isin([0, 1, 2]) & pd.to_numeric(
            frame["h31b"], errors="coerce"
        ).isin([0, 1, 8])
        if "h31c" in frame:
            ari_strict_valid = ari_loose_valid & pd.to_numeric(
                frame["h31c"], errors="coerce"
            ).isin([1, 2, 3, 6, 8])
        else:
            ari_strict_valid = pd.Series(False, index=frame.index)
        analysis_ready = diarrhoea_valid & exposure[
            "infrastructure_state"
        ].ne("unknown")
        state_counts = (
            exposure.loc[analysis_ready, "infrastructure_state"]
            .value_counts()
            .reindex(expected_states, fill_value=0)
        )
        wealth_valid = (
            pd.to_numeric(frame["v190"], errors="coerce").isin([1, 2, 3, 4, 5])
            if "v190" in frame
            else pd.Series(False, index=frame.index)
        )
        asset_values = pd.DataFrame(
            {
                variable: pd.to_numeric(frame[variable], errors="coerce").where(
                    pd.to_numeric(frame[variable], errors="coerce").isin([0, 1])
                )
                for variable in variable_spec["asset_variables"]
            }
        )
        minimum_asset_items = int(
            config["analysis"]["primary_model"][
                "asset_score_minimum_observed_items"
            ]
        )
        asset_score = asset_values.mean(axis=1)
        asset_score_valid = asset_values.notna().sum(axis=1).ge(minimum_asset_items)
        asset_score = asset_score.where(asset_score_valid)
        eligible_asset_score = asset_score.loc[eligible]
        valid_asset_proportion = float(eligible_asset_score.notna().mean())
        asset_score_feasible = bool(
            valid_asset_proportion
            >= float(
                config["analysis"]["primary_model"][
                    "asset_score_minimum_valid_proportion"
                ]
            )
            and eligible_asset_score.nunique(dropna=True) > 1
        )
        output_rows.append(
            {
                "country_code": inventory_row["country_code"],
                "survey_year": int(inventory_row["survey_year"]),
                "survey_id": inventory_row["survey_id"],
                "kr_rows": len(frame),
                "eligible_living_children_0_59m": int(eligible.sum()),
                "diarrhoea_valid_count": int(diarrhoea_valid.sum()),
                "ari_loose_valid_count": int(ari_loose_valid.sum()),
                "ari_strict_variable_available": "h31c" in frame,
                "ari_strict_valid_count": int(ari_strict_valid.sum()),
                "wealth_available": "v190" in frame,
                "wealth_valid_count": int((eligible & wealth_valid).sum()),
                "asset_indicator_count": len(variable_spec["asset_variables"]),
                "asset_score_valid_count": int(
                    (eligible & asset_score_valid).sum()
                ),
                "asset_score_valid_proportion": valid_asset_proportion,
                "asset_score_standard_deviation": float(
                    eligible_asset_score.std(skipna=True)
                ),
                "asset_score_feasible": asset_score_feasible,
                "analysis_ready_count": int(analysis_ready.sum()),
                "adequate_count": int(state_counts["adequate"]),
                "wash_only_gap_count": int(state_counts["wash_only_gap"]),
                "energy_only_gap_count": int(state_counts["energy_only_gap"]),
                "double_gap_count": int(state_counts["double_gap"]),
                "states_present": int((state_counts > 0).sum()),
                "minimum_state_count": int(state_counts.min()),
            }
        )

    report_dir.mkdir(parents=True, exist_ok=True)
    preflight_path = report_dir / "survey_preflight.csv"
    availability_path = report_dir / "variable_availability.csv"
    classification_path = report_dir / "classification_audit.csv"
    pd.DataFrame(output_rows).to_csv(preflight_path, index=False)
    pd.DataFrame(availability_rows).to_csv(availability_path, index=False)
    pd.DataFrame(classification_rows).to_csv(classification_path, index=False)

    preflight = pd.DataFrame(output_rows)
    status = "PASS_DHS_HARMONIZATION_PREFLIGHT"
    if (
        len(preflight) != 16
        or int(preflight["diarrhoea_valid_count"].min()) == 0
        or int(preflight["analysis_ready_count"].min()) == 0
        or int(preflight["ari_strict_variable_available"].sum()) != 13
        or int(preflight["ari_strict_valid_count"].gt(0).sum()) != 12
        or int(preflight["wealth_available"].sum()) != 14
        or int(preflight["asset_score_feasible"].sum()) == 0
    ):
        status = "FAIL_DHS_HARMONIZATION_PREFLIGHT"
    manifest = {
        "status": status,
        "generated_at_utc": _utc_now(),
        "claim_boundary": config["project"]["claim_boundary"],
        "survey_count": len(preflight),
        "country_count": int(preflight["country_code"].nunique()),
        "eligible_living_children_0_59m": int(
            preflight["eligible_living_children_0_59m"].sum()
        ),
        "diarrhoea_valid_count": int(preflight["diarrhoea_valid_count"].sum()),
        "analysis_ready_count": int(preflight["analysis_ready_count"].sum()),
        "strict_ari_comparable_surveys": int(
            preflight["ari_strict_variable_available"].sum()
        ),
        "strict_ari_analyzable_surveys": int(
            preflight["ari_strict_valid_count"].gt(0).sum()
        ),
        "wealth_comparable_surveys": int(preflight["wealth_available"].sum()),
        "asset_score_feasible_surveys": int(
            preflight["asset_score_feasible"].sum()
        ),
        "surveys_with_all_four_exposure_states": int(
            preflight["states_present"].eq(4).sum()
        ),
        "surveys_meeting_primary_exposure_group_minimum": int(
            (
                preflight["double_gap_count"].ge(
                    int(
                        config["analysis"]["primary_model"][
                            "minimum_exposure_group_count"
                        ]
                    )
                )
                & (
                    preflight["analysis_ready_count"]
                    - preflight["double_gap_count"]
                ).ge(
                    int(
                        config["analysis"]["primary_model"][
                            "minimum_exposure_group_count"
                        ]
                    )
                )
            ).sum()
        ),
        "surveys_meeting_four_state_reference_minimum": int(
            preflight["adequate_count"].ge(50).sum()
        ),
        "minimum_analysis_ready_count": int(
            preflight["analysis_ready_count"].min()
        ),
        "minimum_state_count_across_surveys": int(
            preflight["minimum_state_count"].min()
        ),
        "results_not_estimated": True,
        "outputs": {
            "survey_preflight": str(preflight_path),
            "variable_availability": str(availability_path),
            "classification_audit": str(classification_path),
        },
        "hashes": {
            "config_sha256": _sha256(config_path),
            "dta_inventory_sha256": _sha256(dta_inventory_path),
            "survey_preflight_sha256": _sha256(preflight_path),
            "variable_availability_sha256": _sha256(availability_path),
            "classification_audit_sha256": _sha256(classification_path),
        },
    }
    manifest_path = report_dir / "preflight_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if status != "PASS_DHS_HARMONIZATION_PREFLIGHT":
        raise DHSCrossScaleError(json.dumps(manifest, indent=2))
    return manifest

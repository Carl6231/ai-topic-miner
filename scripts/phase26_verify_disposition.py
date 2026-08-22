"""Verify exhaustive and exclusive disposition of v13 analytical artifacts."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]
V13 = PROJECT / "reports/manuscript_package_v13_method_revision"
V14 = PROJECT / "reports/manuscript_package_v14_certainty_stability_reconstruction"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    inventory = pd.read_csv(V14 / "disposition/v13_artifact_disposition.csv")
    components = pd.read_csv(V14 / "disposition/analysis_component_disposition.csv")
    manifest = json.loads((V14 / "disposition/disposition_manifest.json").read_text())
    live = {
        str(path.relative_to(V13))
        for root in [V13 / "analysis", V13 / "figures", V13 / "tables"]
        for path in root.iterdir()
        if path.is_file()
    }
    require(len(live) == 62, "Live v13 analytical-artifact count changed")
    require(len(inventory) == 62, "Disposition inventory does not contain 62 rows")
    require(inventory["source_file"].nunique() == 62, "A v13 artifact has multiple dispositions")
    require(set(inventory["source_file"]) == live, "Disposition inventory and live v13 files differ")
    require(set(inventory["destination"]) == {"MAIN", "SUPPLEMENT", "ARCHIVE"}, "Invalid destination set")
    require((inventory["reuse_as_is"] == False).all(), "A v13 artifact is marked for as-is reuse")
    require((inventory["reason"].str.len() >= 20).all(), "A disposition lacks a substantive reason")
    require(manifest["artifacts_with_one_disposition"] == 62, "Manifest disposition count mismatch")
    require(sum(manifest["destination_counts"].values()) == 62, "Manifest destination closure failed")
    require(len(components) == 15 and components["component_id"].nunique() == 15, "Component matrix mismatch")
    require(set(components["disposition"]) == {"MAIN", "SUPPLEMENT", "ARCHIVE"}, "Component destination set mismatch")

    competing = components[
        components["component_id"].isin(["C07", "C08", "C09", "C10", "C11", "C12"])
    ]
    require((competing["disposition"] == "ARCHIVE").all(), "A competing second-story analysis remains in submission")
    require(
        (inventory.loc[inventory["source_file"].str.contains("causal_policy"), "destination"] == "ARCHIVE").all(),
        "A policy artifact remains in submission",
    )
    require(
        (inventory.loc[inventory["source_file"].str.contains("Figure_[4-6]", regex=True), "destination"] == "ARCHIVE").all(),
        "A multimodel or policy figure remains in submission",
    )

    print(
        json.dumps(
            {
                "status": "PASS",
                "checks": 14,
                "artifacts": len(inventory),
                "components": len(components),
                "destination_counts": inventory["destination"].value_counts().to_dict(),
                "as_is_reuse": 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

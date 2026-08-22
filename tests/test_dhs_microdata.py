from __future__ import annotations

import csv
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from topic_miner.dhs_microdata import (
    DHSMicrodataError,
    prepare_dhs_microdata,
)


def _write_manifest(path: Path, filename: str, size: int) -> None:
    row = {
        "filename": filename,
        "country_code": "KE",
        "file_type_code": "KR",
        "survey_release_code": "99",
        "format_code": "DT",
        "survey_year": 2010,
        "survey_id": "KE2010DHS",
        "file_type": "Children's Recode",
        "file_size_bytes": size,
        "include_main_window": True,
        "exclusion_reason": "",
    }
    path.parent.mkdir(parents=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)


def _write_stata_zip(
    archive_path: Path,
    temporary_dir: Path,
    member_name: str = "KEKR99FL.DTA",
) -> None:
    dta_path = temporary_dir / "input.dta"
    pd.DataFrame({"v005": [1, 2], "h11": [0, 2]}).to_stata(
        dta_path,
        write_index=False,
        variable_labels={
            "v005": "sample weight",
            "h11": "had diarrhea recently",
        },
    )
    archive_path.parent.mkdir(parents=True)
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.write(dta_path, member_name)


def test_prepare_dhs_microdata_extracts_and_audits_stata_metadata(
    tmp_path: Path,
) -> None:
    root = tmp_path / "dhs"
    archive_path = root / "raw/survey_stata/zips/KEKR99DT.ZIP"
    _write_stata_zip(archive_path, tmp_path)
    manifest_path = root / "manifests/survey_stata_inventory.csv"
    _write_manifest(manifest_path, archive_path.name, archive_path.stat().st_size)

    audit = prepare_dhs_microdata(
        manifest_path=manifest_path,
        zip_dir=archive_path.parent,
        extracted_dir=root / "raw/survey_stata/extracted",
        manifest_dir=root / "manifests",
        audit_path=root / "audit/extraction.json",
    )

    extracted = root / "raw/survey_stata/extracted/KEKR99DT/KEKR99FL.DTA"
    variables = pd.read_csv(
        root / "manifests/survey_stata_variable_metadata.csv"
    )
    assert extracted.exists()
    assert audit["status"] == "PASS_DHS_EXTRACTION_AND_SCHEMA_AUDIT"
    assert set(variables["variable_name"]) == {"v005", "h11"}
    assert variables.set_index("variable_name").loc["h11", "variable_label"] == (
        "had diarrhea recently"
    )


def test_prepare_dhs_microdata_rejects_unsafe_dta_member(
    tmp_path: Path,
) -> None:
    root = tmp_path / "dhs"
    archive_path = root / "raw/survey_stata/zips/KEKR99DT.ZIP"
    _write_stata_zip(archive_path, tmp_path, "../KEKR99FL.DTA")
    manifest_path = root / "manifests/survey_stata_inventory.csv"
    _write_manifest(manifest_path, archive_path.name, archive_path.stat().st_size)

    with pytest.raises(DHSMicrodataError, match="Unsafe ZIP member path"):
        prepare_dhs_microdata(
            manifest_path=manifest_path,
            zip_dir=archive_path.parent,
            extracted_dir=root / "raw/survey_stata/extracted",
            manifest_dir=root / "manifests",
            audit_path=root / "audit/extraction.json",
        )

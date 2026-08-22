from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import pandas as pd
from pandas.io.stata import StataReader


class DHSMicrodataError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _private_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)


def _write_private_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise DHSMicrodataError(f"Refusing to write an empty CSV: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    path.chmod(0o600)


def _write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    path.chmod(0o600)


def load_locked_inventory(manifest_path: Path) -> pd.DataFrame:
    inventory = pd.read_csv(manifest_path)
    required = {
        "filename",
        "country_code",
        "file_type_code",
        "survey_release_code",
        "format_code",
        "survey_year",
        "survey_id",
        "file_size_bytes",
        "include_main_window",
    }
    missing = required - set(inventory.columns)
    if missing:
        raise DHSMicrodataError(
            f"DHS manifest is missing columns: {sorted(missing)}"
        )
    include = (
        inventory["include_main_window"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map({"true": True, "false": False})
    )
    if include.isna().any():
        raise DHSMicrodataError("DHS manifest has invalid include_main_window values")
    locked = inventory.loc[include].copy()
    if locked.empty:
        raise DHSMicrodataError("DHS manifest has no files in the locked window")
    if locked["filename"].duplicated().any():
        duplicates = locked.loc[
            locked["filename"].duplicated(), "filename"
        ].tolist()
        raise DHSMicrodataError(f"Duplicate locked filenames: {duplicates}")
    locked["survey_year"] = pd.to_numeric(
        locked["survey_year"], errors="raise"
    ).astype(int)
    locked["file_size_bytes"] = pd.to_numeric(
        locked["file_size_bytes"], errors="raise"
    ).astype(int)
    return locked.sort_values(
        ["country_code", "survey_year", "file_type_code"]
    ).reset_index(drop=True)


def _validated_dta_member(archive: zipfile.ZipFile) -> zipfile.ZipInfo:
    corrupt_member = archive.testzip()
    if corrupt_member is not None:
        raise DHSMicrodataError(f"Corrupt ZIP member: {corrupt_member}")
    dta_members = [
        member
        for member in archive.infolist()
        if not member.is_dir() and member.filename.lower().endswith(".dta")
    ]
    if len(dta_members) != 1:
        raise DHSMicrodataError(
            f"Expected exactly one DTA member, found {len(dta_members)}"
        )
    member = dta_members[0]
    member_path = PurePosixPath(member.filename)
    if member_path.is_absolute() or ".." in member_path.parts:
        raise DHSMicrodataError(f"Unsafe ZIP member path: {member.filename}")
    return member


def _extract_member(
    archive: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    target: Path,
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.parent.chmod(0o700)
    if target.exists() and target.stat().st_size == member.file_size:
        target.chmod(0o600)
        return
    temporary = target.with_suffix(target.suffix + ".part")
    with archive.open(member) as source, temporary.open("wb") as destination:
        shutil.copyfileobj(source, destination, length=1024 * 1024)
    temporary.chmod(0o600)
    os.replace(temporary, target)
    target.chmod(0o600)


def _stata_metadata(
    path: Path,
    inventory_row: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with StataReader(path, convert_categoricals=False) as reader:
        variable_labels = reader.variable_labels()
        value_labels = reader.value_labels()
        variables = list(reader._varlist)
        label_sets = list(reader._lbllist)
        storage_types = [str(value) for value in reader._typlist]
        display_formats = list(reader._fmtlist)
        inventory = {
            **inventory_row,
            "dta_filename": path.name,
            "dta_size_bytes": path.stat().st_size,
            "dta_sha256": _sha256(path),
            "observation_count": int(reader._nobs),
            "variable_count": int(reader._nvar),
            "data_label": str(reader.data_label or ""),
            "time_stamp": str(reader.time_stamp or ""),
        }
        metadata_rows = []
        for index, variable in enumerate(variables):
            label_set = label_sets[index]
            metadata_rows.append(
                {
                    "country_code": inventory_row["country_code"],
                    "survey_year": inventory_row["survey_year"],
                    "survey_id": inventory_row["survey_id"],
                    "file_type_code": inventory_row["file_type_code"],
                    "archive_filename": inventory_row["filename"],
                    "dta_filename": path.name,
                    "variable_name": variable,
                    "variable_label": variable_labels.get(variable, ""),
                    "storage_type": storage_types[index],
                    "display_format": display_formats[index],
                    "value_label_set": label_set,
                    "value_label_count": len(value_labels.get(label_set, {})),
                }
            )
    return inventory, metadata_rows


def prepare_dhs_microdata(
    manifest_path: Path,
    zip_dir: Path,
    extracted_dir: Path,
    manifest_dir: Path,
    audit_path: Path,
    expected_file_types: set[str] | None = None,
) -> dict[str, Any]:
    locked = load_locked_inventory(manifest_path)
    for directory in (
        extracted_dir,
        manifest_dir,
        audit_path.parent,
    ):
        _private_directory(directory)

    extracted_inventory: list[dict[str, Any]] = []
    variable_metadata: list[dict[str, Any]] = []
    for row in locked.to_dict(orient="records"):
        archive_path = zip_dir / str(row["filename"])
        if not archive_path.exists():
            raise DHSMicrodataError(f"Missing locked archive: {archive_path}")
        if archive_path.stat().st_size != int(row["file_size_bytes"]):
            raise DHSMicrodataError(
                f"Archive size mismatch for {archive_path.name}: "
                f"{archive_path.stat().st_size} != {row['file_size_bytes']}"
            )
        with zipfile.ZipFile(archive_path) as archive:
            member = _validated_dta_member(archive)
            target = (
                extracted_dir
                / archive_path.stem
                / PurePosixPath(member.filename).name
            )
            _extract_member(archive, member, target)
        inventory_row = {
            "filename": str(row["filename"]),
            "country_code": str(row["country_code"]),
            "file_type_code": str(row["file_type_code"]),
            "survey_release_code": str(row["survey_release_code"]),
            "format_code": str(row["format_code"]),
            "survey_year": int(row["survey_year"]),
            "survey_id": str(row["survey_id"]),
            "archive_size_bytes": archive_path.stat().st_size,
            "archive_sha256": _sha256(archive_path),
            "extracted_path": str(target),
        }
        dta_row, variables = _stata_metadata(target, inventory_row)
        extracted_inventory.append(dta_row)
        variable_metadata.extend(variables)

    dta_inventory_path = manifest_dir / "survey_stata_dta_inventory.csv"
    variable_metadata_path = manifest_dir / "survey_stata_variable_metadata.csv"
    _write_private_csv(dta_inventory_path, extracted_inventory)
    _write_private_csv(variable_metadata_path, variable_metadata)

    expected_surveys = (
        locked[["country_code", "survey_year", "survey_id"]]
        .drop_duplicates()
        .shape[0]
    )
    type_counts = (
        pd.DataFrame(extracted_inventory)["file_type_code"]
        .value_counts()
        .sort_index()
        .to_dict()
    )
    status = "PASS_DHS_EXTRACTION_AND_SCHEMA_AUDIT"
    if expected_file_types is not None and (
        set(type_counts) != expected_file_types
        or set(type_counts.values()) != {expected_surveys}
    ):
        status = "FAIL_DHS_EXTRACTION_AND_SCHEMA_AUDIT"
    audit = {
        "status": status,
        "generated_at_utc": _utc_now(),
        "archive_count": len(extracted_inventory),
        "survey_count": int(expected_surveys),
        "country_count": int(locked["country_code"].nunique()),
        "file_type_counts": {
            str(key): int(value) for key, value in type_counts.items()
        },
        "extracted_dta_total_bytes": sum(
            int(row["dta_size_bytes"]) for row in extracted_inventory
        ),
        "total_observations_across_recode_files": sum(
            int(row["observation_count"]) for row in extracted_inventory
        ),
        "variable_metadata_rows": len(variable_metadata),
        "outputs": {
            "dta_inventory": str(dta_inventory_path),
            "variable_metadata": str(variable_metadata_path),
        },
    }
    _write_private_json(audit_path, audit)
    if status != "PASS_DHS_EXTRACTION_AND_SCHEMA_AUDIT":
        raise DHSMicrodataError(json.dumps(audit, indent=2))
    return audit

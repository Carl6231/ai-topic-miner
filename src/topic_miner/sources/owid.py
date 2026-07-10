from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
import requests


GRAPHER_BASE = "https://ourworldindata.org/grapher"


class OwidError(RuntimeError):
    pass


def _safe_slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


def _download_text(url: str, timeout: int = 30) -> str:
    try:
        response = requests.get(url, timeout=timeout)
    except requests.RequestException as exc:
        raise OwidError(f"OWID request failed: {url}: {exc}") from exc
    if response.status_code != 200:
        raise OwidError(f"OWID request failed {response.status_code}: {url}")
    return response.content.decode("utf-8")


def _metadata_columns(metadata: dict[str, Any]) -> dict[str, dict[str, Any]]:
    columns: dict[str, dict[str, Any]] = {}
    raw_columns = metadata.get("columns")
    if isinstance(raw_columns, dict):
        for _, col in raw_columns.items():
            if not isinstance(col, dict):
                continue
            names = {
                col.get("titleShort"),
                col.get("titleLong"),
                col.get("title"),
                col.get("name"),
                col.get("slug"),
            }
            for name in names:
                if name:
                    columns[str(name)] = col
    return columns


def fetch_chart(
    spec: dict[str, Any],
    raw_dir: str | Path,
    use_cache: bool = True,
    strict: bool = False,
    status: dict[str, Any] | None = None,
) -> pd.DataFrame:
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    slug = spec["slug"]
    csv_path = raw_dir / f"{_safe_slug(slug)}.csv"
    meta_path = raw_dir / f"{_safe_slug(slug)}.metadata.json"
    if status is not None:
        status.update(
            {
                "source": "owid",
                "chart": slug,
                "status": "started",
                "observation_count": 0,
                "detail": "",
            }
        )

    try:
        if not (use_cache and csv_path.exists()):
            csv_path.write_text(_download_text(f"{GRAPHER_BASE}/{slug}.csv"), encoding="utf-8")
        if not (use_cache and meta_path.exists()):
            meta_path.write_text(_download_text(f"{GRAPHER_BASE}/{slug}.metadata.json"), encoding="utf-8")
    except OwidError as exc:
        if status is not None:
            status.update({"status": "blocked_by_network", "detail": str(exc)})
        if strict:
            raise
        return pd.DataFrame()

    try:
        df = pd.read_csv(csv_path)
    except (OSError, UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        if status is not None:
            status.update({"status": "parse_failed", "detail": str(exc)})
        if strict:
            raise OwidError(f"Unable to parse OWID CSV for {slug}: {exc}") from exc
        return pd.DataFrame()
    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        metadata = {}

    id_cols = [c for c in ["Entity", "Code", "Year"] if c in df.columns]
    value_cols = [c for c in df.columns if c not in id_cols]
    if not {"Entity", "Year"}.issubset(df.columns) or not value_cols:
        if status is not None:
            status.update({"status": "empty", "detail": "unexpected OWID CSV shape"})
        if strict:
            raise OwidError(f"Unexpected OWID CSV shape for {slug}: {df.columns.tolist()}")
        return pd.DataFrame()

    meta_columns = _metadata_columns(metadata)
    long = df.melt(id_vars=id_cols, value_vars=value_cols, var_name="owid_variable", value_name="value")
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long = long.dropna(subset=["value"])

    rows = []
    for _, row in long.iterrows():
        variable = str(row["owid_variable"])
        col_meta = meta_columns.get(variable, {})
        title = col_meta.get("titleShort") or col_meta.get("title") or variable
        unit = spec.get("unit") or col_meta.get("unit") or col_meta.get("shortUnit") or ""
        indicator_id = f"owid:{slug}:{_safe_slug(variable)}"
        rows.append(
            {
                "source": "owid",
                "dataset": f"OWID Grapher chart: {slug}",
                "indicator_id": indicator_id,
                "indicator_name": title,
                "theme": spec.get("theme", "unknown"),
                "role": spec.get("role", "unknown"),
                "direction": spec.get("direction", "neutral"),
                "unit": unit,
                "country_code": row.get("Code"),
                "country_name": row.get("Entity"),
                "year": int(row["Year"]),
                "value": row["value"],
            }
        )
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.dropna(subset=["country_code"])
        out = out[out["country_code"].astype(str).str.len() == 3]
    if status is not None:
        status.update(
            {
                "status": "success" if not out.empty else "empty",
                "observation_count": int(len(out)),
                "detail": "" if not out.empty else "no country observations after normalization",
            }
        )
    return out


def fetch_owid(
    specs: list[dict[str, Any]],
    raw_dir: str | Path,
    strict: bool = False,
    statuses: list[dict[str, Any]] | None = None,
) -> pd.DataFrame:
    frames = []
    for spec in specs:
        status: dict[str, Any] = {}
        try:
            frame = fetch_chart(spec, raw_dir=raw_dir, strict=strict, status=status)
        except OwidError:
            if statuses is not None:
                statuses.append(status)
            raise
        if statuses is not None:
            statuses.append(status)
        if not frame.empty:
            frames.append(frame)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

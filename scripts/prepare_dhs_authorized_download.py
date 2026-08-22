#!/usr/bin/env python3
"""Audit a DHS download-manager URL list and prepare restricted local inputs."""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path


API_URL = (
    "https://api.dhsprogram.com/rest/dhs/datasets"
    "?countryIds=KE,LB,NP,NI,ZM&fileFormat=DT&perpage=10000"
)
ALLOWED_COUNTRIES = {"KE", "LB", "NI", "NP", "ZM"}
ALLOWED_TYPES = {"BR", "HR", "IR", "KR", "PR"}
FILENAME_PATTERN = re.compile(
    r"^(KE|LB|NI|NP|ZM)(BR|HR|IR|KR|PR)[A-Z0-9]{2}DT\.ZIP$"
)
URL_PATTERN = re.compile(r"https?://[^\s]+")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="DHS text file containing URLs")
    parser.add_argument("output_root", type=Path, help="Restricted DHS directory")
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2021)
    return parser.parse_args()


def read_urls(path: Path) -> list[str]:
    text = html.unescape(path.read_text(encoding="utf-8"))
    urls = [match.group(0).rstrip(".,;") for match in URL_PATTERN.finditer(text)]
    if not urls:
        raise SystemExit(f"No URLs found in {path}")
    return urls


def filename_from_url(url: str) -> str:
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    values = query.get("Filename")
    if not values:
        raise SystemExit("A URL is missing its Filename parameter")
    return values[0].upper()


def fetch_catalog() -> dict[str, dict[str, object]]:
    with urllib.request.urlopen(API_URL, timeout=60) as response:
        payload = json.load(response)
    return {
        str(row["FileName"]).upper(): row
        for row in payload["Data"]
        if row.get("FileName")
    }


def write_private_text(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)


def main() -> None:
    args = parse_args()
    output_root = args.output_root.resolve()
    url_dir = output_root / "url_lists"
    manifest_dir = output_root / "manifests"
    audit_dir = output_root / "audit"
    for directory in (output_root, url_dir, manifest_dir, audit_dir):
        directory.mkdir(parents=True, exist_ok=True)
        directory.chmod(0o700)

    urls = read_urls(args.input)
    entries = [(filename_from_url(url), url) for url in urls]
    filenames = [filename for filename, _ in entries]
    duplicate_filenames = sorted(
        filename for filename in set(filenames) if filenames.count(filename) > 1
    )
    unexpected_filenames = sorted(
        filename for filename in filenames if not FILENAME_PATTERN.fullmatch(filename)
    )

    catalog = fetch_catalog()
    unmatched_filenames = sorted(
        filename for filename in filenames if filename not in catalog
    )
    if duplicate_filenames or unexpected_filenames or unmatched_filenames:
        raise SystemExit(
            json.dumps(
                {
                    "duplicate_filenames": duplicate_filenames,
                    "unexpected_filenames": unexpected_filenames,
                    "unmatched_filenames": unmatched_filenames,
                },
                indent=2,
            )
        )

    rows: list[dict[str, object]] = []
    url_by_filename = dict(entries)
    for filename in sorted(filenames):
        source = catalog[filename]
        year = int(source["SurveyYear"])
        include = args.start_year <= year <= args.end_year
        rows.append(
            {
                "filename": filename,
                "country_code": filename[:2],
                "file_type_code": filename[2:4],
                "survey_release_code": filename[4:6],
                "format_code": filename[-6:-4],
                "survey_year": year,
                "survey_id": source["SurveyId"],
                "file_type": source["FileType"],
                "file_size_bytes": int(source["FileSize"]),
                "include_main_window": include,
                "exclusion_reason": "" if include else "outside_2000_2021",
            }
        )

    included = [row for row in rows if row["include_main_window"]]
    excluded = [row for row in rows if not row["include_main_window"]]
    sorted_rows = sorted(
        rows,
        key=lambda row: (
            str(row["country_code"]),
            int(row["survey_year"]),
            str(row["file_type_code"]),
        ),
    )

    all_url_path = url_dir / "survey_stata_all_authorized_urls.txt"
    main_url_path = url_dir / "survey_stata_2000_2021_urls.txt"
    write_private_text(
        all_url_path,
        [url_by_filename[str(row["filename"])] for row in sorted_rows],
    )
    write_private_text(
        main_url_path,
        [
            url_by_filename[str(row["filename"])]
            for row in sorted_rows
            if row["include_main_window"]
        ],
    )

    manifest_path = manifest_dir / "survey_stata_inventory.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(sorted_rows)
    manifest_path.chmod(0o600)

    audit = {
        "status": "PASS_READY_FOR_DOWNLOAD",
        "source_url_count": len(urls),
        "unique_filename_count": len(set(filenames)),
        "matched_official_catalog_count": len(rows),
        "allowed_countries": sorted(ALLOWED_COUNTRIES),
        "allowed_file_types": sorted(ALLOWED_TYPES),
        "format_code": "DT",
        "main_window": [args.start_year, args.end_year],
        "main_window_file_count": len(included),
        "excluded_outside_window_file_count": len(excluded),
        "main_window_total_bytes": sum(
            int(row["file_size_bytes"]) for row in included
        ),
        "all_authorized_total_bytes": sum(
            int(row["file_size_bytes"]) for row in rows
        ),
        "duplicate_filenames": duplicate_filenames,
        "unexpected_filenames": unexpected_filenames,
        "unmatched_filenames": unmatched_filenames,
        "output_files": {
            "all_urls": str(all_url_path),
            "main_window_urls": str(main_url_path),
            "manifest": str(manifest_path),
        },
    }
    audit_path = audit_dir / "survey_stata_url_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    audit_path.chmod(0o600)

    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Verify that the frozen DHS/WHO/JMP construct sources remain reachable."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests


SOURCE = Path(
    "reports/ars_pipeline/stage1_research/phase2_investigation/"
    "official_variable_source_audit.md"
)
OUTPUT = Path(
    "reports/ars_pipeline/stage2_writing/reference_corpus/"
    "official_source_reachability.json"
)
USER_AGENT = "DHS-cross-scale-research/1.0 (academic source verification)"


def main() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", text)
    records = []
    for label, url in links:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
        records.append(
            {
                "label": label,
                "requested_url": url,
                "final_url": response.url,
                "host": urlparse(response.url).hostname,
                "status_code": response.status_code,
                "bytes": len(response.content),
                "content_type": response.headers.get("content-type", ""),
                "reachable": response.status_code == 200
                and len(response.content) > 1_000,
            }
        )

    status = (
        "PASS_OFFICIAL_SOURCE_REACHABILITY"
        if records and all(record["reachable"] for record in records)
        else "REVIEW_REQUIRED_OFFICIAL_SOURCE_REACHABILITY"
    )
    result = {
        "status": status,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_audit_path": str(SOURCE),
        "source_count": len(records),
        "reachable_count": sum(record["reachable"] for record in records),
        "records": records,
        "interpretive_limit": (
            "HTTP reachability verifies current availability, not that every "
            "page is version-frozen. Manuscript claims must remain tied to the "
            "archived construct audit and be rechecked immediately before submission."
        ),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

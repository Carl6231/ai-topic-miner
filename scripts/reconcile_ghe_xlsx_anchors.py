from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from topic_miner.ghe_reconciliation import reconcile_ghe_anchors


def main() -> None:
    config = yaml.safe_load(
        Path("config/infectious_child_mortality.yml").read_text(encoding="utf-8")
    )
    outcomes = pd.read_csv(
        "data/processed/infectious_screen/who_ghe_under5_outcomes.csv"
    )
    payload = reconcile_ghe_anchors(
        outcomes,
        cause_codes=[
            int(spec["code"])
            for spec in config["who_ghe"]["causes"]
            if spec.get("required", True)
        ],
        expected_country_count=int(config["who_ghe"]["expected_country_count"]),
        report_dir="reports/infectious_screen",
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

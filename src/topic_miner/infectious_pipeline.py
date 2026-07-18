from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from topic_miner.config import load_yaml
from topic_miner.ghe_reconciliation import GheReconciliationError, reconcile_ghe_anchors
from topic_miner.infectious_screen import (
    SCREEN_SIGNALS,
    build_country_year_panel,
    build_mismatch_candidates,
    summarize_trajectories,
    threshold_sensitivity,
)
from topic_miner.io import write_csv, write_json
from topic_miner.sources.who_ghe import WhoGheError, fetch_under5_outcomes
from topic_miner.sources.worldbank import WorldBankClient, WorldBankError


PROCESSED_DIR = Path("data/processed/infectious_screen")
REPORT_DIR = Path("reports/infectious_screen")
RAW_WHO_DIR = Path("data/raw/infectious_screen/who_ghe")
RAW_WDI_DIR = Path("data/raw/infectious_screen/worldbank")
WDI_LICENSE_URL = "https://datacatalog.worldbank.org/public-licenses"


def _wdi_license_snapshot(spec: dict[str, Any]) -> dict[str, Any]:
    snapshot = {
        "indicator_page": f"https://data.worldbank.org/indicator/{spec['id']}",
        "world_bank_license": "CC BY 4.0 unless the indicator states otherwise",
        "world_bank_license_url": WDI_LICENSE_URL,
        "upstream_provider": spec.get("upstream_provider", "unknown"),
    }
    if spec["id"] == "EG.CFT.ACCS.ZS":
        snapshot["upstream_license_note"] = (
            "World Bank page shows CC BY 4.0 while the upstream note includes "
            "CC BY-NC 3.0 IGO; commercial redistribution remains unknown"
        )
    return snapshot


def _fetch_wdi(
    specs: list[dict[str, Any]],
    statuses: list[dict[str, Any]],
    start_year: int,
    end_year: int,
) -> pd.DataFrame:
    client = WorldBankClient(timeout=60)
    frames: list[pd.DataFrame] = []
    for spec in specs:
        accessed_at_utc = datetime.now(timezone.utc).isoformat()
        required = bool(spec.get("required", False))
        cache_path = RAW_WDI_DIR / f"indicator_{str(spec['id']).replace('.', '_')}.json"
        meta_path = cache_path.with_suffix(".meta.json")
        cache_existed = cache_path.exists() and meta_path.exists()
        cache_metadata: dict[str, Any] | None = None
        if cache_existed:
            try:
                cache_metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                cache_existed = bool(cache_metadata.get("retrieved_at_utc"))
            except (OSError, json.JSONDecodeError):
                cache_existed = False
        license_snapshot = _wdi_license_snapshot(spec)
        try:
            frame = client.fetch_indicator(
                spec,
                raw_dir=RAW_WDI_DIR,
                countries_only=False,
                use_cache=cache_existed,
            )
        except (WorldBankError, json.JSONDecodeError, OSError) as exc:
            statuses.append(
                {
                    "source": "worldbank",
                    "indicator_id": spec["id"],
                    "required": required,
                    "status": "parse_failed" if cache_existed else "blocked_by_source_or_network",
                    "accessed_at_utc": accessed_at_utc,
                    "http_status": None,
                    "transport_status": "cache_hit" if cache_existed else "request_failed",
                    "field_dictionary": [],
                    "license_snapshot": license_snapshot,
                    "observation_count": 0,
                    "detail": str(exc),
                }
            )
            if required:
                raise WorldBankError(str(exc)) from exc
            continue
        status = (
            "cached_success" if cache_existed else "success"
        ) if not frame.empty else "empty"
        in_window = frame[frame["year"].between(start_year, end_year)] if not frame.empty else frame
        raw_rows = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else []
        raw_fields = sorted(
            {str(key) for row in raw_rows if isinstance(row, dict) for key in row}
        )
        raw_sha256 = hashlib.sha256(cache_path.read_bytes()).hexdigest() if cache_path.exists() else ""
        if not cache_existed:
            cache_metadata = {
                "endpoint_url": f"https://api.worldbank.org/v2/country/all/indicator/{spec['id']}",
                "retrieved_at_utc": accessed_at_utc,
                "http_status": 200,
                "raw_record_count": len(raw_rows),
                "raw_sha256": raw_sha256,
                "raw_field_dictionary": raw_fields,
                "license_snapshot": license_snapshot,
            }
            meta_path.write_text(
                json.dumps(cache_metadata, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        assert cache_metadata is not None
        statuses.append(
            {
                "source": "worldbank",
                "indicator_id": spec["id"],
                "required": required,
                "status": status,
                "accessed_at_utc": accessed_at_utc,
                "http_status": None if cache_existed else 200,
                "transport_status": "cache_hit" if cache_existed else "http_success",
                "upstream_retrieved_at_utc": cache_metadata["retrieved_at_utc"],
                "observation_count": int(len(frame)),
                "analysis_window_observation_count": int(len(in_window)),
                "analysis_window_country_count_including_aggregates": int(
                    in_window["country_code"].nunique()
                )
                if not in_window.empty
                else 0,
                "analysis_window_year_min": int(in_window["year"].min()) if not in_window.empty else None,
                "analysis_window_year_max": int(in_window["year"].max()) if not in_window.empty else None,
                "endpoint_url": f"https://api.worldbank.org/v2/country/all/indicator/{spec['id']}",
                "raw_cache_path": str(cache_path),
                "cache_metadata_path": str(meta_path),
                "raw_sha256": raw_sha256,
                "raw_field_dictionary": raw_fields,
                "analysis_field_dictionary": list(frame.columns),
                "license_snapshot": license_snapshot,
                "detail": "" if not frame.empty else "no observations returned",
            }
        )
        if required and frame.empty:
            raise WorldBankError(f"World Bank returned no observations for {spec['id']}")
        if not frame.empty:
            frames.append(frame)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _coverage_audit(panel: pd.DataFrame, start_year: int, end_year: int) -> pd.DataFrame:
    if panel.empty:
        return pd.DataFrame()
    metrics = [
        "under5_death_rate_per_100k",
        "under5_deaths",
        "wash_access",
        "household_energy_access",
        "health_spending_gdp_percent",
        "health_spending_ppp_per_capita",
        "female_secondary_enrollment_lagged",
        "fertility_rate",
    ]
    rows = []
    for cause_name, frame in panel.groupby("cause_name"):
        for metric in metrics:
            if metric not in frame:
                continue
            observed = frame.dropna(subset=[metric])
            rows.append(
                {
                    "requested_start_year": start_year,
                    "requested_end_year": end_year,
                    "cause_name": cause_name,
                    "metric": metric,
                    "observations": int(len(observed)),
                    "countries": int(observed["country_code"].nunique()),
                    "year_min": int(observed["year"].min()) if not observed.empty else pd.NA,
                    "year_max": int(observed["year"].max()) if not observed.empty else pd.NA,
                    "country_year_coverage_fraction": (
                        float(len(observed) / len(frame)) if len(frame) else 0.0
                    ),
                }
            )
    return pd.DataFrame(rows)


def _format_number(value: Any, digits: int = 2) -> str:
    if pd.isna(value):
        return "NA"
    return f"{float(value):.{digits}f}"


def _write_report(
    config: dict[str, Any],
    manifest: dict[str, Any],
    summary: pd.DataFrame,
    candidates: pd.DataFrame,
) -> None:
    study = config.get("study") or {}
    lines = [
        "# Infectious child mortality infrastructure-mismatch screening",
        "",
        f"**Run status:** `{manifest['status']}`",
        "",
        f"**Public redistribution status:** `{manifest['public_redistribution_status']}`",
        "",
        f"**Study title:** {study.get('title', '')}",
        "",
        "## What this run establishes",
        "",
        "This is a country-level descriptive screen. It identifies concordant and discordant trajectories; it does not estimate causal effects, attributable deaths, or intervention effectiveness.",
        "",
        "WHO GHE under-five outcomes are constructed by summing the official `Y0T1` and `Y1T4` age groups for both sexes (`TOTAL`). The analysis rate is then recomputed as summed deaths divided by summed under-five population times 100,000. No age-group interpolation is used.",
        "",
        "WASH is the row-wise mean of safely managed drinking-water and safely managed sanitation coverage, requiring both values. Household energy is the corresponding mean of clean-cooking and electricity access, also requiring both values. Current health expenditure as a percentage of GDP is the primary spending context; PPP per-capita spending is retained as a sensitivity context. Five-year-lagged female secondary enrolment (a participation proxy, not attainment) and fertility are also contextual trajectories and do not determine the primary mismatch label. Malaria is acquired as a disabled optional branch but is not screened or included in the mandatory XLSX reconciliation gate; its failure cannot block the diarrhoea/LRI mainline.",
        "",
        "## Eligibility and thresholds",
        "",
        f"- Requested period: {config['analysis']['start_year']}–{config['analysis']['end_year']}.",
        f"- Endpoint windows: {config['analysis']['start_window'][0]}–{config['analysis']['start_window'][1]} and {config['analysis']['end_window'][0]}–{config['analysis']['end_window'][1]}.",
        f"- Minimum observed years per core metric: {config['analysis']['min_years_per_core_metric']}.",
        f"- Minimum endpoint span: {config['analysis']['min_endpoint_span_years']} years.",
        f"- Primary robust-z threshold: {config['analysis']['robust_z_threshold']}.",
        f"- Robust-z values are clipped to ±{config['analysis'].get('robust_z_clip', 5.0)} for ranking stability after thresholding.",
        "",
        "A `mortality_lag_mismatch` means service gains were relatively strong while mortality improvement was relatively weak. A `service_gain_lag_mismatch` means mortality improvement was relatively strong despite weak service gains; it does not by itself imply low final access because ceiling effects are possible. A `double_gap_high_burden` combines relatively high final mortality with relatively low final WASH and household-energy access. These labels are relative screens within each cause, not clinical or causal classifications.",
        "",
        "## Coverage gate",
        "",
    ]
    eligible = summary[summary.get("screen_eligible", False)] if not summary.empty else pd.DataFrame()
    if eligible.empty:
        lines.append("No country-cause rows passed the prespecified coverage gate.")
    else:
        for cause_name, frame in eligible.groupby("cause_name"):
            counts = {
                signal: int(frame[signal].fillna(False).sum())
                for signal in SCREEN_SIGNALS
            }
            lines.append(
                f"- {cause_name}: {len(frame)} eligible countries; non-exclusive signal counts: "
                + ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
                + "."
            )

    lines.extend(["", "## Highest-priority screening signals", ""])
    if candidates.empty:
        lines.append("No country-cause rows crossed the primary screening thresholds.")
    else:
        columns = [
            "country_code",
            "country_name",
            "cause_name",
            "screen_label",
            "under5_death_rate_per_100k_end",
            "under5_deaths_end",
            "wash_access_end",
            "household_energy_access_end",
            "priority_score",
        ]
        for signal, signal_frame in candidates.groupby("screen_label"):
            lines.extend([f"### {signal}", ""])
            lines.append("| Country | Cause | Final mortality rate | Final deaths | Final WASH | Final energy | Priority score |")
            lines.append("|---|---|---:|---:|---:|---:|---:|")
            for _, row in signal_frame.sort_values("priority_score", ascending=False).head(8)[columns].iterrows():
                lines.append(
                    f"| {row['country_name']} ({row['country_code']}) | {row['cause_name']} | "
                    f"{_format_number(row['under5_death_rate_per_100k_end'])} | "
                    f"{_format_number(row['under5_deaths_end'], 0)} | "
                    f"{_format_number(row['wash_access_end'])} | "
                    f"{_format_number(row['household_energy_access_end'])} | "
                    f"{_format_number(row['priority_score'])} |"
                )
            lines.append("")

    lines.extend(["", "## Absolute burden context", ""])
    if not summary.empty:
        lines.append("| Country | Cause | Final under-five deaths | Final rate per 100,000 |")
        lines.append("|---|---|---:|---:|")
        burden_rows = (
            summary.dropna(subset=["under5_deaths_end"])
            .sort_values("under5_deaths_end", ascending=False)
            .groupby("cause_name", group_keys=False)
            .head(5)
        )
        for _, row in burden_rows.iterrows():
            lines.append(
                f"| {row['country_name']} ({row['country_code']}) | {row['cause_name']} | "
                f"{_format_number(row['under5_deaths_end'], 0)} | "
                f"{_format_number(row['under5_death_rate_per_100k_end'])} |"
            )

    lines.extend(
        [
            "",
            "## Interpretation limits",
            "",
            "- All observations are ecological country-year estimates; relationships cannot be transferred to individuals or interpreted as effects.",
            "- WHO GHE values are modelled estimates with uncertainty. The source exposes age-cell bounds, but they are not summed into a claimed under-five interval or propagated through ranking because joint uncertainty information is unavailable.",
            "- Safely managed WASH coverage is missing for some countries and may be estimated by the source. Complete-case eligibility can change the country universe.",
            "- Clean cooking and electricity are combined only as a household-energy service screen; they are not assumed to share one biological pathway.",
            "- Malaria is an optional secondary outcome because it is geographically concentrated and zero-heavy; it must be reported separately from the two required outcomes.",
            "- Health spending, lagged female secondary enrolment, and fertility are contextual markers, not adjustment variables in a causal model.",
            "",
            "## Official sources",
            "",
            "- WHO GHE OData table: https://xmart-api-public.who.int/DEX_CMS/GHE_FULL",
            "- WHO GHE landing page: https://www.who.int/data/global-health-estimates/",
            "- World Bank Indicators API: https://api.worldbank.org/v2/",
            "- Local official-source audit: docs/research/2026-07-18-child-infectious-mortality-wash-energy-source-audit.md",
            "- Recommended WHO citation: Global Health Estimates 2021: Deaths by Cause, Age, Sex, by Country and by Region, 2000-2021. Geneva: World Health Organization; 2024.",
            "- Licensing gate: WHO does not state a dataset-specific Creative Commons licence on the GHE download page. Until clarified, do not publish the complete raw or reconstructable row-level GHE dataset.",
            "",
            "## Artifacts",
            "",
        ]
    )
    lines.extend(f"- `{path}`" for path in manifest["outputs"])
    lines.extend(["", "## Machine-readable source status", "", "```json"])
    lines.append(json.dumps(manifest["source_status"], ensure_ascii=False, indent=2))
    lines.append("```")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "RUN_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_infectious_screen(config_path: str | Path) -> dict[str, Any]:
    config = load_yaml(config_path)
    for path in (PROCESSED_DIR, REPORT_DIR, RAW_WHO_DIR, RAW_WDI_DIR):
        path.mkdir(parents=True, exist_ok=True)

    source_status: list[dict[str, Any]] = []
    status_path = REPORT_DIR / "source_status.json"
    analysis = config["analysis"]
    try:
        outcomes = fetch_under5_outcomes(
            config["who_ghe"]["causes"],
            raw_dir=RAW_WHO_DIR,
            start_year=int(analysis["start_year"]),
            end_year=int(analysis["end_year"]),
            expected_country_count=int(config["who_ghe"]["expected_country_count"]),
            statuses=source_status,
        )
        try:
            required_cause_codes = sorted(
                int(spec["code"])
                for spec in config["who_ghe"]["causes"]
                if spec.get("required", True)
            )
            reconciliation = reconcile_ghe_anchors(
                outcomes,
                cause_codes=required_cause_codes,
                expected_country_count=int(config["who_ghe"]["expected_country_count"]),
                report_dir=REPORT_DIR,
            )
        except GheReconciliationError as exc:
            source_status.append(
                {
                    "source": "who_ghe_xlsx_anchors",
                    "required": True,
                    "status": "blocked_by_source_or_network",
                    "detail": str(exc),
                }
            )
            raise
        source_status.append(
            {
                "source": "who_ghe_xlsx_anchors",
                "required": True,
                "status": "success",
                "comparison_rows": reconciliation["rows"],
                "maximum_absolute_difference_deaths": reconciliation[
                    "maximum_absolute_difference_deaths"
                ],
                "request_audit_path": str(REPORT_DIR / "xlsx_anchor_reconciliation.csv"),
                "field_dictionary": "Recorded per workbook request in request_audit_path",
                "who_release": "Global Health Estimates 2021",
                "method_version": "Deaths by Cause, Age, Sex, by Country and by Region, 2000-2021; published 2024",
                "license_snapshot": {
                    "status": "BLOCKER_GHE_REDISTRIBUTION_LICENSE",
                    "terms_url": "https://www.who.int/about/policies/terms-of-use",
                },
                "detail": reconciliation["status"],
            }
        )
        optional_acquired = sorted(
            set(int(code) for code in outcomes["cause_code"].dropna().unique())
            - set(required_cause_codes)
        )
        if optional_acquired:
            source_status.append(
                {
                    "source": "who_ghe_xlsx_anchors_optional",
                    "required": False,
                    "status": "not_run_optional_branch_disabled",
                    "cause_codes": optional_acquired,
                    "detail": "Optional disabled outcomes do not participate in the mainline hard gate.",
                }
            )
        wdi = _fetch_wdi(
            config["worldbank"]["indicators"],
            source_status,
            start_year=int(analysis["start_year"]),
            end_year=int(analysis["end_year"]),
        )
    except (WhoGheError, GheReconciliationError, WorldBankError):
        write_json(status_path, {"status": "BLOCKED", "sources": source_status})
        raise

    write_json(status_path, {"status": "complete", "sources": source_status})
    panel = build_country_year_panel(outcomes, wdi, config)
    summary = summarize_trajectories(panel, config)
    candidates = build_mismatch_candidates(summary, config["study"]["claim_boundary"])
    sensitivity = threshold_sensitivity(
        summary, [float(value) for value in analysis["sensitivity_thresholds"]]
    )
    coverage = _coverage_audit(
        panel, start_year=int(analysis["start_year"]), end_year=int(analysis["end_year"])
    )

    output_frames = {
        PROCESSED_DIR / "who_ghe_under5_outcomes.csv": outcomes,
        PROCESSED_DIR / "wdi_services_and_context.csv": wdi,
        PROCESSED_DIR / "country_year_panel.csv": panel,
        REPORT_DIR / "trajectory_summary.csv": summary,
        REPORT_DIR / "mismatch_candidates.csv": candidates,
        REPORT_DIR / "coverage_audit.csv": coverage,
        REPORT_DIR / "threshold_sensitivity.csv": sensitivity,
    }
    for path, frame in output_frames.items():
        write_csv(path, frame)

    required_causes = {
        int(spec["code"]) for spec in config["who_ghe"]["causes"] if spec.get("required", True)
    }
    eligible_counts = (
        summary[summary.get("screen_eligible", False)]
        .groupby("cause_code")["country_code"]
        .nunique()
        .to_dict()
        if not summary.empty
        else {}
    )
    minimum = int(analysis.get("min_eligible_countries_per_required_cause", 80))
    failed_causes = [code for code in required_causes if int(eligible_counts.get(code, 0)) < minimum]
    run_status = "PASS_DESCRIPTIVE_SCREEN" if not failed_causes else "BLOCKED_COVERAGE_GATE"
    outputs = [str(path) for path in output_frames] + [str(status_path), str(REPORT_DIR / "RUN_REPORT.md")]
    for reconciliation_path in [
        REPORT_DIR / "xlsx_anchor_reconciliation.csv",
        REPORT_DIR / "xlsx_anchor_reconciliation.json",
    ]:
        outputs.append(str(reconciliation_path))
    manifest = {
        "status": run_status,
        "public_redistribution_status": config["study"]["redistribution_status"],
        "claim_boundary": config["study"]["claim_boundary"],
        "config": str(config_path),
        "requested_start_year": int(analysis["start_year"]),
        "requested_end_year": int(analysis["end_year"]),
        "requested_start_window": list(analysis["start_window"]),
        "requested_end_window": list(analysis["end_window"]),
        "source_status": source_status,
        "outcome_rows": int(len(outcomes)),
        "wdi_rows": int(len(wdi)),
        "panel_rows": int(len(panel)),
        "eligible_country_counts_by_cause_code": {str(k): int(v) for k, v in eligible_counts.items()},
        "minimum_eligible_countries_per_required_cause": minimum,
        "failed_required_cause_codes": failed_causes,
        "candidate_rows": int(len(candidates)),
        "outputs": outputs + [str(REPORT_DIR / "run_manifest.json")],
    }
    _write_report(config, manifest, summary, candidates)
    write_json(REPORT_DIR / "run_manifest.json", manifest)
    return manifest

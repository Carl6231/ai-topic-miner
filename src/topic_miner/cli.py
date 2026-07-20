from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from topic_miner.analysis import build_indicator_profile, discover_candidates, filter_observations_for_analysis
from topic_miner.config import get_analysis_config, load_yaml, owid_specs, worldbank_specs
from topic_miner.countries import attach_country_metadata, build_country_metadata, country_filter_summary
from topic_miner.io import ensure_project_dirs, read_json, read_observations, write_csv, write_json
from topic_miner.llm import synthesize_with_openai
from topic_miner.report import write_markdown_report
from topic_miner.sources.owid import OwidError, fetch_owid
from topic_miner.sources.worldbank import WorldBankError, fetch_worldbank


OBS_PATH = Path("data/processed/observations.csv")
COUNTRY_METADATA_PATH = Path("data/processed/country_metadata.csv")
PROFILE_PATH = Path("reports/indicator_profile.csv")
CANDIDATES_PATH = Path("reports/candidates.csv")
TOP_MD_PATH = Path("reports/top_candidates.md")
LLM_MD_PATH = Path("reports/llm_synthesis.md")
SUMMARY_PATH = Path("reports/run_summary.json")
FETCH_STATUS_PATH = Path("reports/fetch_status.json")
METHOD_STATUS_PATH = Path("reports/method_status.json")
SENSITIVITY_PATH = Path("reports/sensitivity_summary.csv")
FIGURE_SUMMARY_PATH = Path("reports/figures/figure_summary.csv")
FIGURES_DIR = Path("reports/figures")


def _load_config_and_analysis(path: str | Path) -> tuple[dict, dict]:
    cfg = load_yaml(path)
    return cfg, get_analysis_config(cfg)


def _write_fetch_status(statuses: list[dict]) -> dict:
    payload = {
        "sources": statuses,
        "degraded": any(status.get("status") != "success" for status in statuses),
    }
    write_json(FETCH_STATUS_PATH, payload)
    return payload


def _write_method_status(statuses: list[dict]) -> dict:
    payload = {
        "methods": statuses,
        "degraded": any(status.get("status") != "completed" for status in statuses),
    }
    write_json(METHOD_STATUS_PATH, payload)
    return payload


def _read_country_metadata() -> pd.DataFrame:
    if COUNTRY_METADATA_PATH.exists():
        return pd.read_csv(COUNTRY_METADATA_PATH)
    obs = read_observations(OBS_PATH)
    metadata = build_country_metadata(obs)
    write_csv(COUNTRY_METADATA_PATH, metadata)
    return metadata


def _read_observations_with_metadata() -> pd.DataFrame:
    obs = read_observations(OBS_PATH)
    metadata = _read_country_metadata()
    return attach_country_metadata(obs, metadata)


def _candidate_key(row: pd.Series) -> str:
    return "|".join(
        [
            str(row.get("candidate_type", "")),
            str(row.get("outcome_indicator", "")),
            str(row.get("driver_indicators") or row.get("driver_indicator", "")),
        ]
    )


def _run_sensitivity(obs: pd.DataFrame, analysis_cfg: dict) -> pd.DataFrame:
    windows = [(1990, 2023), (2000, 2023), (2010, 2023)]
    rows = []
    for start_year, end_year in windows:
        cfg = dict(analysis_cfg)
        cfg["start_year"] = start_year
        cfg["end_year"] = end_year
        candidates = discover_candidates(obs, cfg)
        for rank, (_, row) in enumerate(candidates.iterrows(), start=1):
            rows.append(
                {
                    "window": f"{start_year}-{end_year}",
                    "candidate_key": _candidate_key(row),
                    "candidate_id": row.get("candidate_id"),
                    "rank": rank,
                    "score": row.get("score"),
                    "candidate_type": row.get("candidate_type"),
                    "outcome_indicator": row.get("outcome_indicator"),
                    "driver_indicators": row.get("driver_indicators") or row.get("driver_indicator"),
                    "n_countries_used": row.get("n_countries_used"),
                    "evidence_country_codes": row.get("evidence_country_codes"),
                    "title_seed": row.get("title_seed"),
                }
            )

    out = pd.DataFrame(rows)
    if out.empty:
        write_csv(SENSITIVITY_PATH, out)
        return out

    grouped = out.groupby("candidate_key")
    out["present_in_windows"] = out["candidate_key"].map(grouped["window"].nunique())
    out["score_range"] = out["candidate_key"].map(grouped["score"].max() - grouped["score"].min())
    out["score_changed_substantially"] = out["score_range"] >= 0.15
    out["country_evidence_changed"] = out["candidate_key"].map(grouped["evidence_country_codes"].nunique()) > 1
    write_csv(SENSITIVITY_PATH, out.sort_values(["present_in_windows", "window", "rank"], ascending=[False, True, True]))
    return out


def _plot_top_candidate_figures(obs: pd.DataFrame, candidates: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for rank, (_, candidate) in enumerate(candidates.head(limit).iterrows(), start=1):
        candidate_id = str(candidate["candidate_id"])
        outcome = str(candidate["outcome_indicator"]).split(",")[0]
        driver = str(candidate.get("driver_indicators") or candidate.get("driver_indicator")).split(",")[0]
        country_codes = [c for c in str(candidate.get("evidence_country_codes") or "").split(",") if c][:3]
        year_min = int(candidate.get("year_min_used"))
        year_max = int(candidate.get("year_max_used"))
        needed = [outcome, driver]
        sub = obs[
            (obs["country_code"].isin(country_codes))
            & (obs["indicator_id"].isin(needed))
            & (obs["year"] >= year_min)
            & (obs["year"] <= year_max)
        ].copy()
        figure_path = FIGURES_DIR / f"top_candidate_{rank:02d}_{candidate_id}.png"
        if len(country_codes) < 1 or sub["indicator_id"].nunique() < 2 or sub["country_code"].nunique() < 1:
            rows.append(
                {
                    "rank": rank,
                    "candidate_id": candidate_id,
                    "figure_path": str(figure_path),
                    "status": "skipped",
                    "reason": "insufficient plotted country-indicator data",
                }
            )
            continue

        fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
        for ax, indicator in zip(axes, needed):
            frame = sub[sub["indicator_id"] == indicator]
            for country_code, group in frame.groupby("country_code"):
                label = f"{group['country_name'].iloc[0]} ({country_code})"
                group = group.sort_values("year")
                ax.plot(group["year"], group["value"], marker="o", markersize=2, linewidth=1, label=label)
            name = frame["indicator_name"].iloc[0] if not frame.empty else indicator
            ax.set_title(name)
            ax.set_ylabel("value")
            ax.legend(fontsize=7)
        axes[-1].set_xlabel("year")
        fig.suptitle(f"Top candidate {rank}: {candidate_id}")
        fig.tight_layout()
        fig.savefig(figure_path, dpi=150)
        plt.close(fig)
        rows.append(
            {
                "rank": rank,
                "candidate_id": candidate_id,
                "figure_path": str(figure_path),
                "status": "written",
                "reason": "",
            }
        )

    summary = pd.DataFrame(rows)
    write_csv(FIGURE_SUMMARY_PATH, summary)
    return summary


def cmd_fetch(args: argparse.Namespace) -> None:
    ensure_project_dirs()
    cfg, _ = _load_config_and_analysis(args.config)
    frames = []
    source_statuses: list[dict] = []

    wb = worldbank_specs(cfg)
    if wb:
        try:
            frame = fetch_worldbank(
                wb,
                raw_dir="data/raw/worldbank",
                # Raw observations retain aggregates; analysis filters them later.
                countries_only=False,
            )
        except WorldBankError as exc:
            source_statuses.append(
                {
                    "source": "worldbank",
                    "status": "blocked_by_network",
                    "requested_indicators": len(wb),
                    "observation_count": 0,
                    "detail": str(exc),
                }
            )
            _write_fetch_status(source_statuses)
            raise
        source_statuses.append(
            {
                "source": "worldbank",
                "status": "success" if not frame.empty else "empty",
                "requested_indicators": len(wb),
                "observation_count": int(len(frame)),
                "detail": "" if not frame.empty else "no observations returned",
            }
        )
        if not frame.empty:
            frames.append(frame)
            print(f"Fetched World Bank observations: {len(frame):,}")

    owid = owid_specs(cfg)
    if owid:
        owid_cfg = cfg.get("owid") or {}
        try:
            frame = fetch_owid(
                owid,
                raw_dir="data/raw/owid",
                strict=bool(owid_cfg.get("strict", False)),
                statuses=source_statuses,
            )
        except OwidError:
            _write_fetch_status(source_statuses)
            raise
        if not frame.empty:
            frames.append(frame)
            print(f"Fetched OWID observations: {len(frame):,}")

    if not frames:
        _write_fetch_status(source_statuses)
        raise RuntimeError("No observations fetched. Check connectivity and config.")

    obs = pd.concat(frames, ignore_index=True)
    obs = obs.dropna(subset=["country_code", "year", "indicator_id", "value"])
    obs["year"] = pd.to_numeric(obs["year"], errors="coerce").astype("Int64")
    obs["value"] = pd.to_numeric(obs["value"], errors="coerce")
    obs = obs.dropna(subset=["year", "value"])
    obs = obs.sort_values(["indicator_id", "country_code", "year"])
    write_csv(OBS_PATH, obs)
    status = _write_fetch_status(source_statuses)
    print(f"Wrote {OBS_PATH}: {len(obs):,} rows, {obs['indicator_id'].nunique()} indicators")
    print(f"Wrote {FETCH_STATUS_PATH}: degraded={status['degraded']}")
    metadata = build_country_metadata(obs)
    write_csv(COUNTRY_METADATA_PATH, metadata)
    print(f"Wrote {COUNTRY_METADATA_PATH}: {len(metadata):,} country metadata rows")


def cmd_profile(args: argparse.Namespace) -> None:
    ensure_project_dirs()
    obs = read_observations(OBS_PATH)
    profile = build_indicator_profile(obs)
    write_csv(PROFILE_PATH, profile)
    print(f"Wrote {PROFILE_PATH}: {len(profile):,} indicators")


def cmd_discover(args: argparse.Namespace) -> None:
    ensure_project_dirs()
    cfg, analysis_cfg = _load_config_and_analysis(args.config)
    obs = _read_observations_with_metadata()
    filtered = filter_observations_for_analysis(obs, analysis_cfg)
    print(
        "Analysis country filter: "
        f"{obs['country_code'].nunique()} before, {filtered['country_code'].nunique()} after"
    )
    method_statuses: list[dict] = []
    candidates = discover_candidates(obs, analysis_cfg, method_statuses=method_statuses)
    status = _write_method_status(method_statuses)
    write_csv(CANDIDATES_PATH, candidates)
    write_markdown_report(candidates, TOP_MD_PATH, limit=int(args.limit or analysis_cfg.get("top_n_candidates", 30)))
    print(f"Wrote {CANDIDATES_PATH}: {len(candidates):,} candidates")
    print(f"Wrote {TOP_MD_PATH}")
    print(f"Wrote {METHOD_STATUS_PATH}: degraded={status['degraded']}")


def cmd_synthesize(args: argparse.Namespace) -> None:
    ensure_project_dirs()
    if not CANDIDATES_PATH.exists():
        raise FileNotFoundError(f"Candidates not found: {CANDIDATES_PATH}. Run discover first.")
    candidates = pd.read_csv(CANDIDATES_PATH)
    limit = int(args.limit)
    write_markdown_report(candidates, TOP_MD_PATH, limit=limit)
    print(f"Wrote deterministic Markdown report: {TOP_MD_PATH}")

    text = synthesize_with_openai(candidates, limit=limit, model=args.model, prompt_path="prompts/synthesize_topic.md")
    if text is None:
        print("OPENAI_API_KEY is not set; skipped LLM synthesis.")
        return
    LLM_MD_PATH.write_text(text, encoding="utf-8")
    print(f"Wrote LLM synthesis: {LLM_MD_PATH}")


def cmd_run_mvp(args: argparse.Namespace) -> None:
    cmd_fetch(args)
    cmd_profile(args)
    cmd_discover(args)
    synth_args = argparse.Namespace(limit=args.limit, model=args.model)
    cmd_synthesize(synth_args)

    cfg, analysis_cfg = _load_config_and_analysis(args.config)
    obs = _read_observations_with_metadata()
    filtered = filter_observations_for_analysis(obs, analysis_cfg)
    sensitivity = _run_sensitivity(obs, analysis_cfg)
    candidates = pd.read_csv(CANDIDATES_PATH) if CANDIDATES_PATH.exists() else pd.DataFrame()
    figures = _plot_top_candidate_figures(filtered, candidates, limit=5) if not candidates.empty else pd.DataFrame()
    filter_summary = country_filter_summary(obs, filtered)
    summary = {
        "observations_rows": int(len(obs)),
        "indicators": int(obs["indicator_id"].nunique()),
        "countries": int(obs["country_code"].nunique()),
        "analysis_countries": int(filtered["country_code"].nunique()),
        **filter_summary,
        "year_min": int(obs["year"].min()),
        "year_max": int(obs["year"].max()),
        "analysis_year_min": int(filtered["year"].min()),
        "analysis_year_max": int(filtered["year"].max()),
        "candidates": int(len(candidates)),
        "sensitivity_rows": int(len(sensitivity)),
        "figures_written": int((figures["status"] == "written").sum()) if not figures.empty else 0,
        "fetch_status": read_json(FETCH_STATUS_PATH) if FETCH_STATUS_PATH.exists() else {},
        "method_status": read_json(METHOD_STATUS_PATH) if METHOD_STATUS_PATH.exists() else {},
        "outputs": [
            str(OBS_PATH),
            str(FETCH_STATUS_PATH),
            str(METHOD_STATUS_PATH),
            str(COUNTRY_METADATA_PATH),
            str(PROFILE_PATH),
            str(CANDIDATES_PATH),
            str(TOP_MD_PATH),
            str(SENSITIVITY_PATH),
            str(FIGURE_SUMMARY_PATH),
        ],
    }
    write_json(SUMMARY_PATH, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def cmd_run_infectious_screen(args: argparse.Namespace) -> None:
    from topic_miner.infectious_pipeline import run_infectious_screen

    manifest = run_infectious_screen(args.config)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def cmd_run_infectious_advanced(args: argparse.Namespace) -> None:
    from topic_miner.infectious_advanced_pipeline import run_infectious_advanced

    manifest = run_infectious_advanced(args.config, args.base_config)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def cmd_run_infectious_innovation(args: argparse.Namespace) -> None:
    from topic_miner.infectious_innovation_pipeline import run_infectious_innovation

    manifest = run_infectious_innovation(args.config)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Mine candidate research questions from public country-year datasets.")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="Download and normalize configured data sources.")
    fetch.add_argument("--config", default="config/indicators.yml")
    fetch.set_defaults(func=cmd_fetch)

    profile = sub.add_parser("profile", help="Profile indicator coverage.")
    profile.set_defaults(func=cmd_profile)

    discover = sub.add_parser("discover", help="Run discovery algorithms and rank candidates.")
    discover.add_argument("--config", default="config/indicators.yml")
    discover.add_argument("--limit", type=int, default=None)
    discover.set_defaults(func=cmd_discover)

    synth = sub.add_parser("synthesize", help="Write Markdown report and optional LLM synthesis.")
    synth.add_argument("--config", default="config/indicators.yml")
    synth.add_argument("--limit", type=int, default=15)
    synth.add_argument("--model", default=None)
    synth.set_defaults(func=cmd_synthesize)

    run = sub.add_parser("run-mvp", help="Run fetch, profile, discover, and synthesize.")
    run.add_argument("--config", default="config/indicators.yml")
    run.add_argument("--limit", type=int, default=15)
    run.add_argument("--model", default=None)
    run.set_defaults(func=cmd_run_mvp)

    infectious = sub.add_parser(
        "run-infectious-screen",
        help="Run the WHO GHE plus WDI child-infectious-mortality trajectory screen.",
    )
    infectious.add_argument("--config", default="config/infectious_child_mortality.yml")
    infectious.set_defaults(func=cmd_run_infectious_screen)

    advanced = sub.add_parser(
        "run-infectious-advanced",
        help="Run stability, transition-order, peer, selection, and policy-event analyses.",
    )
    advanced.add_argument("--config", default="config/infectious_advanced.yml")
    advanced.add_argument("--base-config", default="config/infectious_child_mortality.yml")
    advanced.set_defaults(func=cmd_run_infectious_advanced)

    innovation = sub.add_parser(
        "run-infectious-innovation",
        help="Run transition-identifiability, multistate, complementarity, and JMP validation analyses.",
    )
    innovation.add_argument("--config", default="config/infectious_innovation.yml")
    innovation.set_defaults(func=cmd_run_infectious_innovation)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

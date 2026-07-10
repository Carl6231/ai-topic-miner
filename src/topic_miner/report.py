from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def _load_evidence(text: str) -> dict:
    try:
        return json.loads(text)
    except Exception:
        return {}


def candidates_to_markdown(candidates: pd.DataFrame, limit: int = 15) -> str:
    if candidates.empty:
        return "# Top candidate research questions\n\nNo candidates were generated. Check data coverage and thresholds.\n"

    lines: list[str] = ["# Top candidate research questions", ""]
    for i, row in candidates.head(limit).iterrows():
        evidence = _load_evidence(str(row.get("evidence_json", "{}")))
        lines.extend(
            [
                f"## {i + 1}. {row.get('title_seed')}",
                "",
                f"- Candidate ID: `{row.get('candidate_id')}`",
                f"- Type: `{row.get('candidate_type')}`",
                f"- Score: `{row.get('score')}`",
                f"- Themes: {row.get('themes')}",
                f"- Method: {row.get('method')}",
                f"- Observations / countries: {row.get('n_obs')} / {row.get('n_countries')}",
                f"- Analysis years: {row.get('evidence_year_range', 'not recorded')}",
                f"- Quality: {row.get('missingness_flag', 'not recorded')}; {row.get('coverage_warning', 'not recorded')}",
                f"- Evidence countries: {row.get('evidence_country_codes', 'not recorded')}",
                f"- Caveat: {row.get('caveats')}",
                "",
                "Evidence summary:",
                "",
            ]
        )
        if row.get("candidate_type") == "residual_anomaly":
            rel = evidence.get("relation", {})
            lines.append(
                f"The pair `{rel.get('outcome')}` vs `{rel.get('driver')}` was scanned over "
                f"{rel.get('year_min')}–{rel.get('year_max')} using `{rel.get('model')}`."
            )
            highs = evidence.get("high_residual_countries", [])[:5]
            lows = evidence.get("low_residual_countries", [])[:5]
            if highs:
                lines.append("High-residual examples: " + ", ".join(f"{x.get('country_name')} ({x.get('country_code')})" for x in highs))
            if lows:
                lines.append("Low-residual examples: " + ", ".join(f"{x.get('country_name')} ({x.get('country_code')})" for x in lows))
        elif row.get("candidate_type") == "decoupling":
            top = evidence.get("top_countries", [])[:8]
            lines.append(
                f"Decoupling screen for `{evidence.get('outcome')}` and `{evidence.get('pressure')}` "
                f"over {evidence.get('window')}."
            )
            if top:
                lines.append("Top country examples: " + ", ".join(f"{x.get('country_name')} ({x.get('country_code')})" for x in top))
        elif row.get("candidate_type") == "trajectory_cluster":
            reps = evidence.get("representative_countries", [])[:10]
            distinctive = evidence.get("distinctive_indicator_changes_z", {})
            lines.append("Distinctive changes: " + ", ".join(f"{k}: {v}" for k, v in distinctive.items()))
            if reps:
                lines.append("Representative countries: " + ", ".join(f"{x.get('country_name')} ({x.get('country_code')})" for x in reps))
        else:
            lines.append(json.dumps(evidence, ensure_ascii=False)[:1200])
        lines.append("")
    return "\n".join(lines)


def write_markdown_report(candidates: pd.DataFrame, path: str | Path, limit: int = 15) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(candidates_to_markdown(candidates, limit=limit), encoding="utf-8")

#!/usr/bin/env python3
"""Verify the complete method-revision analysis and submission package."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "reports" / "manuscript_package_v13_method_revision"
ANALYSIS = PACKAGE / "analysis"
FIGURES = PACKAGE / "figures"
TABLES = PACKAGE / "tables"
SUBMISSION = PACKAGE / "submission_files"
PREFLIGHT = PACKAGE / "preflight_final"
SCHEMA = ROOT / "schemas" / "advanced_country_audit.schema.json"
REPORT = PACKAGE / "verification_report.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def docx_text(path: Path) -> str:
    with ZipFile(path) as archive:
        parts = [
            name
            for name in archive.namelist()
            if name.startswith("word/") and name.endswith(".xml")
        ]
        xml = "\n".join(archive.read(name).decode("utf-8") for name in parts)
    return " ".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml, re.DOTALL))


class Verification:
    def __init__(self) -> None:
        self.checks: list[dict[str, object]] = []

    def check(self, identifier: str, description: str, condition: bool, evidence: object) -> None:
        self.checks.append(
            {
                "id": identifier,
                "description": description,
                "status": "PASS" if condition else "FAIL",
                "evidence": evidence,
            }
        )

    @property
    def passed(self) -> bool:
        return all(check["status"] == "PASS" for check in self.checks)


def check_analysis(v: Verification) -> None:
    manifest = json.loads((ANALYSIS / "analysis_manifest.json").read_text())
    trajectory = pd.read_csv(ANALYSIS / "trajectory_audit.csv")
    annual = pd.read_csv(ANALYSIS / "annual_panel_analysis.csv")
    full_span = (
        (trajectory["co2_first_year"] == 1990)
        & (trajectory["co2_last_year"] == 2023)
        & (trajectory["energy_first_year"] == 1990)
        & (trajectory["energy_last_year"] == 2023)
    )
    states = {"decline", "stable", "rise"}
    magnitudes = {"stable", "small", "moderate", "large"}
    v.check(
        "M01_ANNUAL_SEGMENTED_TRAJECTORIES",
        "Complete annual trajectories include prespecified segmented fits and turning points.",
        len(trajectory) == 138
        and annual["year"].min() == 1990
        and annual["year"].max() == 2023
        and full_span.all()
        and set(trajectory["co2_model"]) <= {"linear", "segmented"}
        and set(trajectory["energy_model"]) <= {"linear", "segmented"}
        and manifest["segmented_carbon_n"] > 0
        and manifest["segmented_energy_n"] > 0,
        {
            "countries": len(trajectory),
            "annual_rows": len(annual),
            "window": [int(annual["year"].min()), int(annual["year"].max())],
            "segmented_carbon": manifest["segmented_carbon_n"],
            "segmented_energy": manifest["segmented_energy_n"],
        },
    )
    v.check(
        "M02_STABILITY_AND_MAGNITUDE",
        "Each exposure is classified as declining, approximately stable or rising with magnitude.",
        set(trajectory["co2_state"]) == states
        and set(trajectory["energy_state"]) == states
        and set(trajectory["co2_magnitude"]) <= magnitudes
        and set(trajectory["energy_magnitude"]) <= magnitudes
        and "stable" in set(trajectory["co2_magnitude"])
        and "stable" in set(trajectory["energy_magnitude"]),
        {
            "stable_fraction": manifest["stable_fraction"],
            "carbon_states": trajectory["co2_state"].value_counts().to_dict(),
            "energy_states": trajectory["energy_state"].value_counts().to_dict(),
        },
    )

    bootstrap = pd.read_csv(ANALYSIS / "bootstrap_membership.csv")
    probability_columns = [column for column in bootstrap if column.startswith("prob_")]
    probability_sums = bootstrap[probability_columns].sum(axis=1)
    v.check(
        "M03_BLOCK_BOOTSTRAP_PROBABILITIES",
        "Moving-block bootstrap produces valid nine-state probability vectors.",
        len(bootstrap) == 138
        and len(probability_columns) == 9
        and (bootstrap["bootstrap_replicates"] == 400).all()
        and (bootstrap["block_length"] == 4).all()
        and probability_sums.sub(1).abs().max() < 1e-10
        and bootstrap["bootstrap_top_probability"].between(0, 1).all(),
        {
            "countries": len(bootstrap),
            "replicates": int(bootstrap["bootstrap_replicates"].iloc[0]),
            "maximum_probability_sum_error": float(probability_sums.sub(1).abs().max()),
            "top_state_agreement_percent": manifest["bootstrap_primary_top_agreement_percent"],
        },
    )

    benchmark = pd.read_csv(ANALYSIS / "benchmark_agreement.csv")
    classifications = pd.read_csv(ANALYSIS / "benchmark_classifications.csv")
    methods = {"endpoint", "five_year_mean", "theil_sen"}
    v.check(
        "M04_METHOD_BENCHMARKS",
        "Primary segmented labels are compared with endpoint, five-year mean and Theil-Sen benchmarks.",
        len(classifications) == 138
        and set(benchmark["comparison_method"]) == methods
        and methods <= set(classifications.columns)
        and benchmark["agreement_percent"].between(0, 100).all()
        and benchmark["cohen_kappa"].between(-1, 1).all(),
        benchmark.to_dict(orient="records"),
    )

    simulation = pd.read_csv(ANALYSIS / "simulation_classifications.csv")
    breakpoint = pd.read_csv(ANALYSIS / "simulation_breakpoint_recovery.csv")
    simulation_summary = pd.read_csv(ANALYSIS / "simulation_recovery_summary.csv")
    scenario_counts = simulation.groupby(["scenario", "method"])["replicate"].nunique()
    v.check(
        "M05_SIMULATION_RECOVERY",
        "Six scenario families quantify classification and breakpoint recovery.",
        simulation["scenario"].nunique() == 6
        and set(simulation["method"]) == {"segmented", "endpoint", "five_year_mean", "theil_sen"}
        and (scenario_counts == 300).all()
        and len(breakpoint) == 3600
        and len(simulation_summary) == 24
        and simulation_summary["accuracy"].between(0, 1).all(),
        {
            "scenarios": sorted(simulation["scenario"].unique()),
            "replicates_per_scenario_method": sorted(scenario_counts.unique().tolist()),
            "classification_rows": len(simulation),
            "breakpoint_rows": len(breakpoint),
        },
    )

    time_country = pd.read_csv(ANALYSIS / "time_validation_country.csv")
    time_summary = pd.read_csv(ANALYSIS / "time_validation_summary.csv")
    v.check(
        "M06_TEMPORAL_VALIDATION",
        "Time-split and rolling start/end windows assess label stability.",
        len(time_summary) == 10
        and time_country["window"].nunique() == 9
        and {"early_1990_2006", "late_2007_2023"} <= set(time_country["window"])
        and time_summary["agreement_with_full_percent"].dropna().between(0, 100).all(),
        time_summary.to_dict(orient="records"),
    )

    kaya = pd.read_csv(ANALYSIS / "kaya_lmdi_country.csv")
    v.check(
        "M07_KAYA_IDENTITY",
        "Additive LMDI/Kaya decomposition closes numerically for eligible countries.",
        len(kaya) == 133
        and kaya["closure_error"].abs().max() < 1e-10
        and {
            "affluence_contribution",
            "energy_intensity_contribution",
            "carbon_intensity_contribution",
        }
        <= set(kaya.columns),
        {
            "countries": len(kaya),
            "maximum_absolute_closure_error": float(kaya["closure_error"].abs().max()),
            "dominant_components": kaya["dominant_absolute_component"].value_counts().to_dict(),
        },
    )

    fixed_effects = pd.read_csv(ANALYSIS / "panel_fixed_effects_results.csv")
    panel_diagnostics = pd.read_csv(ANALYSIS / "panel_model_diagnostics.csv")
    gamm = json.loads((ANALYSIS / "gamm_summary.json").read_text())
    v.check(
        "M08_PANEL_FE_AND_GAMM",
        "Country/year fixed-effects and nonlinear mixed models are present with diagnostics and an associational boundary.",
        {"two_way_fe_core", "two_way_fe_adjusted", "first_difference"}
        <= set(fixed_effects["model"])
        and len(panel_diagnostics) > 0
        and gamm["converged"] is True
        and gamm["n_countries"] >= 100
        and "Associational" in gamm["interpretation_boundary"],
        {
            "fixed_effect_models": sorted(fixed_effects["model"].unique()),
            "diagnostic_rows": len(panel_diagnostics),
            "gamm_n": gamm["n_observations"],
            "gamm_countries": gamm["n_countries"],
            "gamm_smooth_p": gamm["exposure_smooth_p_value"],
        },
    )

    mixture = json.loads((ANALYSIS / "trajectory_mixture_summary.json").read_text())
    assignments = pd.read_csv(ANALYSIS / "trajectory_mixture_assignments.csv")
    selection = pd.read_csv(ANALYSIS / "trajectory_mixture_selection.csv")
    v.check(
        "M09_TRAJECTORY_MIXTURE",
        "Unsupervised trajectory mixtures include class selection and posterior membership uncertainty.",
        len(assignments) == 138
        and len(selection) >= 2
        and assignments["mixture_class"].nunique() == mixture["selected_classes"]
        and assignments["mixture_max_probability"].between(0, 1).all()
        and assignments["mixture_normalized_entropy"].between(0, 1).all(),
        {
            "selected_classes": mixture["selected_classes"],
            "silhouette": mixture["selected_silhouette"],
            "adjusted_rand_index": mixture["adjusted_rand_index"],
        },
    )

    spatial = json.loads((ANALYSIS / "spatial_model_metadata.json").read_text())
    spatial_diagnostics = pd.read_csv(ANALYSIS / "spatial_diagnostics.csv")
    spatial_models = pd.read_csv(ANALYSIS / "spatial_model_results.csv")
    v.check(
        "M10_SPATIAL_MODELS",
        "Connected spatial weights, Moran diagnostics and spatial lag/error models are present.",
        spatial["weights_components"] == 1
        and set(spatial_diagnostics["variable"]) == {
            "under5_log_change",
            "co2_fitted_log_change",
            "energy_fitted_log_change",
        }
        and {"spatial_lag_ml", "spatial_error_ml"} <= set(spatial_models["model"])
        and len(spatial["residual_diagnostics"]) == 2
        and "not causal" in spatial["interpretation_boundary"],
        {
            "weights": spatial["weights"],
            "components": spatial["weights_components"],
            "morans_i": spatial_diagnostics.set_index("variable")["morans_i"].to_dict(),
            "residual_diagnostics": spatial["residual_diagnostics"],
        },
    )

    causal = json.loads((ANALYSIS / "causal_policy_identification_gate.json").read_text())
    causal_manifest = json.loads((ANALYSIS / "causal_policy_analysis_manifest.json").read_text())
    treated = pd.read_csv(ANALYSIS / "causal_policy_treated_units.csv")
    matches = pd.read_csv(ANALYSIS / "causal_policy_matches.csv")
    v.check(
        "M11_CAUSAL_POLICY_DESIGN",
        "Policy design applies explicit matching, balance and pretrend gates and blocks causal claims when they fail.",
        causal["status"] == "NOT_IDENTIFIED"
        and len(treated) == 10
        and len(matches) == 50
        and causal["n_matched_treated_countries"] == 10
        and len(causal["failed_checks"]) >= 1
        and "must not be described as causal effects" in causal["interpretation"]
        and causal_manifest["bootstrap_replicates"] == 1999,
        {
            "status": causal["status"],
            "treated_countries": causal["n_matched_treated_countries"],
            "matches": len(matches),
            "maximum_absolute_smd": causal["max_absolute_standardized_mean_difference"],
            "pretrend_p": causal["primary_pretrend_joint_test"]["p_value"],
            "failed_checks": causal["failed_checks"],
        },
    )


def check_audit_and_hashes(v: Verification) -> None:
    schema = json.loads(SCHEMA.read_text())
    validator = Draft202012Validator(schema)
    records = [json.loads(line) for line in (ANALYSIS / "country_method_audit.jsonl").read_text().splitlines()]
    errors: list[str] = []
    for index, record in enumerate(records, start=1):
        errors.extend(f"line {index}: {error.message}" for error in validator.iter_errors(record))
        total = sum(record["bootstrap"]["joint_state_probabilities"].values())
        if abs(total - 1) >= 1e-10:
            errors.append(f"line {index}: bootstrap probabilities sum to {total}")
    unique_codes = len({record["country_code"] for record in records})
    v.check(
        "M12_MACHINE_READABLE_AUDIT",
        "All country records validate against the public JSON Schema and preserve unique country keys.",
        len(records) == 138 and unique_codes == 138 and not errors,
        {"records": len(records), "unique_country_codes": unique_codes, "schema_errors": errors[:20]},
    )

    manifest = json.loads((ANALYSIS / "analysis_manifest.json").read_text())
    mismatches = []
    for relative, expected in manifest["input_hashes"].items():
        path = ROOT / relative
        if not path.exists() or sha256(path) != expected:
            mismatches.append(relative)
    for relative, expected in manifest["output_hashes"].items():
        path = PACKAGE / relative
        if not path.exists() or sha256(path) != expected:
            mismatches.append(relative)
    v.check(
        "M13_PROVENANCE_HASHES",
        "Declared immutable input and output hashes match the files on disk.",
        not mismatches,
        {"verified_hashes": len(manifest["input_hashes"]) + len(manifest["output_hashes"]), "mismatches": mismatches},
    )


def check_tests(v: Verification) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_advanced_methods.py", "tests/test_causal_policy.py", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    output = "\n".join(part.strip() for part in [result.stdout, result.stderr] if part.strip())
    v.check(
        "M14_AUTOMATED_TESTS",
        "Focused method and causal-gate unit tests pass in the active environment.",
        result.returncode == 0,
        {"command": "python -m pytest tests/test_advanced_methods.py tests/test_causal_policy.py -q", "exit_code": result.returncode, "output": output[-4000:]},
    )


def check_manuscript_and_package(v: Verification) -> None:
    source = (PACKAGE / "manuscript_source.md").read_text()
    abstract = source.split("## Abstract", 1)[1].split("Keywords:", 1)[0]
    abstract = re.sub(r"^(Objective|Participants|Methods|Results|Conclusion):\s*", "", abstract, flags=re.MULTILINE)
    abstract_words = len(re.findall(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", abstract))
    required_source_text = [
        "NOT_IDENTIFIED",
        "These post-adoption values are not causal effects",
        "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.",
        "The authors declare no competing interests.",
        "OpenAI Codex (GPT-5)",
        "https://github.com/Carl6231/ai-topic-miner",
    ]
    v.check(
        "P01_MANUSCRIPT_CLAIM_BOUNDARIES",
        "Manuscript contains the prespecified declarations, repository citation and noncausal gate language.",
        abstract_words == 200
        and all(text in source for text in required_source_text),
        {"abstract_words": abstract_words, "required_text_present": {text: text in source for text in required_source_text}},
    )

    figure_pairs = [
        (FIGURES / f"Figure_{number}_{stem}.png", FIGURES / f"Figure_{number}_{stem}.pdf")
        for number, stem in [
            (0, "auditable_method_workflow"),
            (1, "annual_trajectories_breakpoints"),
            (2, "uncertainty_benchmarks_time_validation"),
            (3, "simulation_recovery"),
            (4, "kaya_panel_gamm"),
            (5, "mixture_spatial"),
            (6, "causal_policy_gate"),
        ]
    ]
    table_files = sorted(TABLES.glob("Table_[1-6]_*.csv"))
    v.check(
        "P02_FIGURES_AND_TABLES",
        "Seven figures have raster and vector versions and all six reporting tables are present.",
        len(table_files) == 6
        and all(png.exists() and png.stat().st_size > 10_000 and pdf.exists() and pdf.stat().st_size > 1_000 for png, pdf in figure_pairs),
        {
            "figure_pairs": len(figure_pairs),
            "tables": [path.name for path in table_files],
            "missing_or_small_figures": [str(path.relative_to(ROOT)) for pair in figure_pairs for path in pair if not path.exists() or path.stat().st_size <= (10_000 if path.suffix == ".png" else 1_000)],
        },
    )

    expected_docs = [
        "IMIF20_Method_Revision_Manuscript_v1.docx",
        "IMIF20_Method_Revision_Title_Page_v1.docx",
        "IMIF20_Method_Revision_Tables_v1.docx",
        "IMIF20_Method_Revision_Figure_Legends_v1.docx",
        "IMIF20_Method_Revision_Cover_Letter_v1.docx",
        "IMIF20_Method_Revision_Supplementary_Data_v1.zip",
    ]
    missing_docs = [name for name in expected_docs if not (SUBMISSION / name).exists()]
    manuscript_text = docx_text(SUBMISSION / expected_docs[0]) if not missing_docs else ""
    title_text = docx_text(SUBMISSION / expected_docs[1]) if not missing_docs else ""
    unresolved = re.findall(r"\{\{[^}]+\}\}", manuscript_text + title_text)
    v.check(
        "P03_SUBMISSION_DOCUMENTS",
        "Submission documents exist, placeholders are resolved and the designated correspondence note is retained.",
        not missing_docs
        and not unresolved
        and "Zhenhan Li" in title_text
        and "Haoquan Zho" in title_text
        and "journal-designated corresponding author" in title_text,
        {"files": expected_docs, "missing": missing_docs, "unresolved_tokens": unresolved},
    )

    expected_preflight = {"main": 1, "title": 2, "tables": 6, "legends": 1, "cover": 1}
    page_counts = {name: len(list((PREFLIGHT / name).glob("page-*.png"))) for name in expected_preflight}
    pdf_counts = {name: len(list((PREFLIGHT / name).glob("*.pdf"))) for name in expected_preflight}
    v.check(
        "P04_PDF_PREFLIGHT",
        "Every portal-facing DOCX has a current rendered PDF and page-image preflight.",
        all(page_counts[name] >= minimum for name, minimum in expected_preflight.items())
        and all(pdf_counts[name] == 1 for name in expected_preflight),
        {"page_counts": page_counts, "pdf_counts": pdf_counts, "directory": str(PREFLIGHT.relative_to(ROOT))},
    )


def main() -> int:
    verification = Verification()
    try:
        check_analysis(verification)
        check_audit_and_hashes(verification)
        check_tests(verification)
        check_manuscript_and_package(verification)
    except Exception as error:
        verification.check("V00_VERIFIER_RUNTIME", "Verifier completed without an unhandled exception.", False, repr(error))
    report = {
        "schema_version": "method-revision-verification-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "package": str(PACKAGE.relative_to(ROOT)),
        "overall_status": "PASS" if verification.passed else "FAIL",
        "checks_passed": sum(check["status"] == "PASS" for check in verification.checks),
        "checks_total": len(verification.checks),
        "checks": verification.checks,
        "stop_boundary": "PDF preflight completed; final portal Submit was not performed.",
    }
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({key: report[key] for key in ["overall_status", "checks_passed", "checks_total", "stop_boundary"]}, indent=2))
    if not verification.passed:
        for check in verification.checks:
            if check["status"] == "FAIL":
                print(f"FAIL {check['id']}: {check['evidence']}")
    return 0 if verification.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

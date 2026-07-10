import importlib.util
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "phase13_submission_closure.py"


def _load_phase13_module():
    spec = importlib.util.spec_from_file_location("phase13_submission_closure", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_phase13_generator_preserves_frozen_package_invariants(tmp_path):
    phase13 = _load_phase13_module()
    phase13.V6 = tmp_path / "manuscript_package_v6"
    phase13.main()

    reproducibility = pd.read_csv(phase13.V6 / "typology_reproducibility_audit.csv")
    assert not any(column.endswith(".1") for column in reproducibility.columns)
    main = reproducibility[reproducibility["typology_from_existing_file"] != "insufficient_or_excluded"]
    assert main["typology_recomputed_from_locked_rules"].value_counts().to_dict() == {
        "low_pressure_child_survival_gain": 62,
        "pressure_intensive_child_survival_gain": 61,
        "transition_or_special_case": 15,
    }

    case_lock = pd.read_csv(phase13.V6 / "main_example_manual_audit_lock.csv")
    assert set(case_lock["country_name"]) == {"Romania", "United States", "Czechia", "Nepal", "Bangladesh"}
    assert pd.read_csv(phase13.V6 / "claim_boundary_audit_v6.csv")["status"].eq("PASS").all()
    assert "[citation needed]" not in (phase13.V6 / "final_article_candidate_v1.md").read_text(encoding="utf-8")
    report = (phase13.V6 / "PHASE13_RUN_REPORT.md").read_text(encoding="utf-8")
    assert "Passed: 4 tests passed." not in report
    assert "does not execute pytest" in report

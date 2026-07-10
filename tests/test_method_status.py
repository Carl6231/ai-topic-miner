import builtins

from topic_miner.analysis import trajectory_cluster_scan
from tests.test_analysis import synthetic_obs


def test_trajectory_scan_reports_skipped_when_sklearn_is_unavailable(monkeypatch):
    real_import = builtins.__import__

    def unavailable_sklearn(name, *args, **kwargs):
        if name.startswith("sklearn"):
            raise ImportError("scikit-learn is unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", unavailable_sklearn)
    statuses: list[dict] = []

    candidates = trajectory_cluster_scan(
        synthetic_obs(),
        {"start_year": 2000, "end_year": 2014},
        method_statuses=statuses,
    )

    assert candidates.empty
    assert statuses == [
        {
            "method": "trajectory_cluster",
            "status": "skipped",
            "reason": "scikit_learn_not_available",
            "candidate_count": 0,
        }
    ]

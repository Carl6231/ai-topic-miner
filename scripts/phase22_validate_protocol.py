"""Validate the v14 statistical protocol, input hashes and immutable lock."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
PROTOCOL_DIR = (
    PROJECT
    / "reports/manuscript_package_v14_certainty_stability_reconstruction/protocol"
)
PROTOCOL = PROTOCOL_DIR / "statistical_analysis_protocol.json"
LOCK = PROTOCOL_DIR / "statistical_analysis_protocol.lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def validate_protocol() -> dict[str, object]:
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    require(sha256(PROTOCOL) == lock["protocol_sha256"], "Protocol lock mismatch")

    for name, item in protocol["inputs"].items():
        path = PROJECT / item["path"]
        require(path.is_file(), f"Missing locked input: {name}")
        require(sha256(path) == item["sha256"], f"Input hash mismatch: {name}")

    early = protocol["windows"]["early"]
    late = protocol["windows"]["late"]
    require(early[1] < late[0], "Primary windows must not overlap")
    require(early[1] - early[0] == late[1] - late[0], "Primary windows must have equal length")
    require(protocol["trajectory"]["classification_scale"] == "fitted_fractional_change", "State threshold must use fractional change")
    require(protocol["membership_bootstrap"]["replicates"] >= 1000, "Primary membership bootstrap is underpowered")
    require(protocol["certainty_stability"]["high_certainty_min"] == 0.8, "Primary certainty threshold drift")
    require(protocol["certainty_stability"]["low_stability_max"] == 0.2, "Primary low-stability threshold drift")
    require(protocol["certainty_stability"]["high_stability_min"] == 0.8, "Primary high-stability threshold drift")
    require(protocol["reporting"]["primary_null_hypothesis_test"] is False, "Primary analysis must remain descriptive")

    return {
        "status": "PASS",
        "protocol_sha256": lock["protocol_sha256"],
        "locked_inputs_verified": len(protocol["inputs"]),
        "primary_windows": {"early": early, "late": late},
    }


def main() -> None:
    print(json.dumps(validate_protocol(), indent=2))


if __name__ == "__main__":
    main()

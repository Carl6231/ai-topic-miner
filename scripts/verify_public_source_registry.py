from __future__ import annotations

import argparse
import json

from topic_miner.public_source_registry import verify_public_source_registry


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify the public-source registry artifacts")
    parser.add_argument("--config", default="config/public_source_registry.yml")
    args = parser.parse_args()
    print(json.dumps(verify_public_source_registry(args.config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
from pathlib import Path

from app.config import load_inventory
from app.tui import run_app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SSH TUI navigator")
    parser.add_argument(
        "--config",
        required=True,
        help="Path to config file (YAML or JSON)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg_path = Path(args.config)
    inventory = load_inventory(str(cfg_path))
    run_app(inventory)


if __name__ == "__main__":
    main()

"""The `newspaper` command: `check-config` and `run`, as in Command-line interface in `specs/design.md`.

Exit codes: 0 success, 1 run failed, 2 invalid configuration or arguments.
"""

import argparse
import logging
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from newspaper import pipeline
from newspaper.config import ConfigError, load_config
from newspaper.storage import Storage, StorageError

log = logging.getLogger("newspaper")


def choose_path(flag: str | None, env_value: str | None, default: str) -> Path:
    """The flag if given, else the environment variable if set and non-empty, else the default."""
    return Path(flag or env_value or default)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="newspaper", description="A personal engineering newspaper, generated daily.")
    parser.add_argument("--config", metavar="PATH", help="configuration file (default: $NEWSPAPER_CONFIG, then config.yaml)")
    parser.add_argument("--data-dir", metavar="PATH", help="data directory (default: $NEWSPAPER_DATA_DIR, then data)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    commands.add_parser("check-config", help="validate the configuration and print it with defaults filled in")
    run = commands.add_parser("run", help="generate the edition for one date")
    run.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD", help="edition date (default: the next ready time's date)")
    run.add_argument("--reuse", action="store_true", help="keep the date's completed work instead of starting fresh")
    return parser


def _run(args: argparse.Namespace) -> int:
    config = load_config(choose_path(args.config, os.environ.get("NEWSPAPER_CONFIG"), "config.yaml"))
    if args.command == "check-config":
        print(yaml.safe_dump(config.model_dump(mode="json"), sort_keys=False), end="")
        return 0

    day = args.date or pipeline.edition_date(datetime.now(UTC), config.schedule)
    data_dir = choose_path(args.data_dir, os.environ.get("NEWSPAPER_DATA_DIR"), "data")
    with Storage.open(data_dir / "newspaper.db") as storage:
        if args.reuse:
            log.info("edition %s: reusing completed work", day.isoformat())
        else:
            storage.reset_date(day)
            log.info("edition %s: fresh run, cleared the date's stored work", day.isoformat())
        published = pipeline.run(config, storage, day)
    return 0 if published else 1


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = _parser().parse_args()
    try:
        code = _run(args)
    except ConfigError as e:
        for message in e.messages:
            print(message, file=sys.stderr)
        code = 2
    except StorageError as e:
        print(e, file=sys.stderr)
        code = 1
    sys.exit(code)

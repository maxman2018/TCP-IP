"""Offline knowledge asset checks, create-only build and read-only inspection.

No network, credentials, source fetching, editorial approval, or Flask.
Only trusted local paths are accepted; reviewed status remains a human/content
maintenance decision and structural validation is not factual verification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from security_transport.strict_json import parse_json
from .knowledge_store import (MAX_RECORDS, SCHEMA_VERSION, browse_catalog,
                              build_store, get_entry, validate_records)

DEFAULT_SOURCE = Path(__file__).resolve().parent / "knowledge" / "seed-v1.json"
MAX_SOURCE_BYTES = 131072
MAX_SOURCES = 64


def load_sources(paths):
    """Read bounded strict UTF-8 JSON shards and validate across the whole batch."""
    if not isinstance(paths, (list, tuple)) or not 1 <= len(paths) <= MAX_SOURCES:
        raise ValueError("invalid source count")
    records = []
    receipts = []
    for path in paths:
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError("knowledge source missing")
        with path.open("rb") as stream:
            raw = stream.read(MAX_SOURCE_BYTES + 1)
        shard = parse_json(raw, max_bytes=MAX_SOURCE_BYTES, max_depth=8,
                           max_number_chars=16)
        if not isinstance(shard, list) or not shard or len(records) + len(shard) > MAX_RECORDS:
            raise ValueError("invalid knowledge batch")
        records.extend(shard)
        receipts.append({"path": str(path), "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
    return records, {"schema_version": SCHEMA_VERSION, **validate_records(records),
                     "sources": receipts}


def _digest(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _parser():
    parser = argparse.ArgumentParser(description="Offline SQLite knowledge asset tools")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "build"):
        command = commands.add_parser(name)
        command.add_argument("--source", action="append", type=Path,
                             help="repeat for separate JSON shards; default bundled seed")
        if name == "build":
            command.add_argument("--output", type=Path, required=True,
                                 help="new .sqlite3 path; existing file refused")
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--database", required=True, type=Path)
    inspect.add_argument("--id")
    inspect.add_argument("--category", choices=("tcpip", "python"))
    inspect.add_argument("--query")
    inspect.add_argument("--offset", type=int, default=0)
    inspect.add_argument("--limit", type=int, default=20)
    return parser


def main(argv=None):
    """Return fixed exit codes and JSON results; no raw exception or source data on error."""
    args = _parser().parse_args(argv)
    try:
        if args.command in ("check", "build"):
            records, receipt = load_sources(args.source or [DEFAULT_SOURCE])
            if args.command == "build":
                if args.output.suffix != ".sqlite3":
                    raise ValueError("invalid database extension")
                build_store(args.output, records)
                receipt.update(database=str(args.output), database_sha256=_digest(args.output))
            result = {"status": "OK", **receipt}
        elif args.id is not None:
            if (args.category is not None or args.query is not None
                    or args.offset != 0 or args.limit != 20):
                raise ValueError("article and browsing filters are exclusive")
            entry = get_entry(args.database, args.id)
            if entry is None:
                print("KB_NOT_FOUND", file=sys.stderr)
                return 3
            result = {"status": "OK", "entry": entry}
        else:
            result = {"status": "OK", **browse_catalog(
                args.database, category=args.category, query=args.query,
                offset=args.offset, limit=args.limit)}
    except FileExistsError:
        print("KB_OUTPUT_EXISTS", file=sys.stderr)
        return 2
    except (ValueError, OSError, sqlite3.Error):
        print("KB_INPUT_OR_IO_ERROR", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

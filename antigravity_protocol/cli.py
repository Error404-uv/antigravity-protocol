"""Command-line interface for the Antigravity protocol decoder."""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import sys
from pathlib import Path
from typing import Any

from .detect import detect_message
from .schema import Schema, SchemaError
from .wire import DecodeError, decode_message


def _default_schema_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "protocol"


def _load_bytes(args: argparse.Namespace) -> bytes:
    if args.base64:
        text = args.input
        if text is None:
            text = sys.stdin.read()
        text = "".join(text.split())
        try:
            return base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError) as error:
            raise DecodeError(f"invalid base64 input: {error}") from error

    if args.input is None or args.input == "-":
        return sys.stdin.buffer.read()
    return Path(args.input).read_bytes()


def _strip_frame(payload: bytes) -> bytes:
    if len(payload) >= 5 and payload[0] == 0:
        declared = int.from_bytes(payload[1:5], "big")
        if declared == len(payload) - 5:
            return payload[5:]
    raise DecodeError("payload does not contain a single Connect/gRPC frame")


def _print_tree(value: Any, indent: int = 0) -> None:
    prefix = " " * indent
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(child, (dict, list)) and child:
                print(f"{prefix}{key}:")
                _print_tree(child, indent + 2)
            else:
                print(f"{prefix}{key}: {child}")
    elif isinstance(value, list):
        for child in value:
            if isinstance(child, (dict, list)) and child:
                print(f"{prefix}-")
                _print_tree(child, indent + 2)
            else:
                print(f"{prefix}- {child}")
    else:
        print(f"{prefix}{value}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="antigravity-decode",
        description="Decode protobuf payloads using the reconstructed Antigravity schema.",
    )
    parser.add_argument("input", nargs="?", help="Input file, '-' for stdin, or base64 text")
    type_group = parser.add_mutually_exclusive_group()
    type_group.add_argument(
        "--type",
        "-t",
        dest="type_name",
        help="Fully qualified protobuf message type, e.g. google.protobuf.Timestamp",
    )
    type_group.add_argument(
        "--auto",
        action="store_true",
        help="Rank plausible message types heuristically",
    )
    parser.add_argument("--list", nargs="?", const="", metavar="QUERY", help="List message types")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of a tree")
    parser.add_argument("--base64", action="store_true", help="Interpret input as base64")
    parser.add_argument(
        "--framed",
        action="store_true",
        help="Strip a single 5-byte Connect/gRPC frame before decoding",
    )
    parser.add_argument(
        "--schema-dir",
        type=Path,
        default=_default_schema_dir(),
        help="Directory containing .proto or .proto.txt files",
    )
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        schema = Schema.load(args.schema_dir)
    except (OSError, SchemaError) as error:
        print(f"error: {error}")
        return 2

    if args.list is not None:
        names = sorted(schema.messages)
        if args.list:
            names = [name for name in names if args.list.lower() in name.lower()]
        if not names:
            print("No matching message types.")
            return 0
        for name in names:
            print(f"{name} ({len(schema.messages[name].fields)} fields)")
        return 0

    if not args.type_name and not args.auto:
        print("error: --type or --auto is required; use --list QUERY to find a message type.")
        return 2

    try:
        payload = _load_bytes(args)
        if args.framed:
            payload = _strip_frame(payload)

        if args.auto:
            candidates = detect_message(payload, schema, limit=5)
            if not candidates:
                print("error: no plausible message type found")
                return 1
            top_score = candidates[0].score
            tied = [
                candidate.type_name
                for candidate in candidates
                if abs(candidate.score - top_score) < 0.01
            ]
            ambiguous = len(tied) > 1
            if args.json:
                print(
                    json.dumps(
                        {
                            "heuristic": True,
                            "ambiguous": ambiguous,
                            "tied": tied,
                            "candidates": [
                                {
                                    "type": candidate.type_name,
                                    "score": candidate.score,
                                    "known_fields": candidate.known_fields,
                                    "unknown_fields": candidate.unknown_fields,
                                    "coverage": candidate.coverage,
                                }
                                for candidate in candidates
                            ],
                        },
                        indent=2,
                    )
                )
            else:
                print(
                    "Ambiguous heuristic candidates (scores tied; use --type for the authoritative answer)."
                    if ambiguous
                    else "Heuristic candidates (rerun with --type for authoritative decoding):"
                )
                for index, candidate in enumerate(candidates, start=1):
                    print(
                        f"{index}. {candidate.type_name} "
                        f"score={candidate.score:.2f} "
                        f"known={candidate.known_fields} unknown={candidate.unknown_fields} "
                        f"coverage={candidate.coverage:.1%}"
                    )
            return 0

        value = decode_message(payload, args.type_name, schema)
    except (OSError, DecodeError, SchemaError) as error:
        print(f"error: {error}")
        return 2

    if args.json:
        print(json.dumps({"type": args.type_name, "value": value}, indent=2, ensure_ascii=False))
    else:
        print(f"type: {args.type_name}")
        print(f"bytes: {len(payload)}")
        _print_tree(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

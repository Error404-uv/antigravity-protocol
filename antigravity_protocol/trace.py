"""Decode a manifest-driven multi-message trace."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .schema import Schema, SchemaError
from .wire import DecodeError, decode_message


def load_trace(trace_dir: Path, schema: Schema) -> dict[str, Any]:
    trace_dir = Path(trace_dir)
    manifest = json.loads((trace_dir / "manifest.json").read_text(encoding="utf-8"))
    steps = []
    for index, step in enumerate(manifest.get("steps", []), start=1):
        file_name = step["file"]
        type_name = step["type"]
        payload = (trace_dir / file_name).read_bytes()
        steps.append(
            {
                "index": index,
                "phase": step.get("phase", "step"),
                "label": step.get("label", ""),
                "type": type_name,
                "bytes": len(payload),
                "value": decode_message(payload, type_name, schema),
            }
        )
    return {
        "name": manifest.get("name", trace_dir.name),
        "description": manifest.get("description", ""),
        "steps": steps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="antigravity-trace",
        description="Decode a manifest-driven sequence of protocol messages.",
    )
    parser.add_argument("trace", type=Path, help="Directory containing manifest.json and payloads")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument(
        "--schema-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "protocol",
    )
    args = parser.parse_args(argv)

    try:
        schema = Schema.load(args.schema_dir)
        trace = load_trace(args.trace, schema)
    except (OSError, KeyError, json.JSONDecodeError, SchemaError, DecodeError) as error:
        print(f"error: {error}")
        return 2

    if args.json:
        print(json.dumps(trace, indent=2, ensure_ascii=False))
        return 0

    print(f"trace: {trace['name']}")
    if trace["description"]:
        print(trace["description"])
    for step in trace["steps"]:
        print(f"\n{step['index']}. {step['phase']} — {step['type']}")
        if step["label"]:
            print(f"   {step['label']}")
        print(json.dumps(step["value"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

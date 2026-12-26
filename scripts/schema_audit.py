#!/usr/bin/env python3
"""Report how many field types resolve against the rendered schema."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from antigravity_protocol.schema import SCALAR_TYPES, Schema


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "protocol",
    )
    args = parser.parse_args()

    schema = Schema.load(args.dir)
    total = 0
    unresolved: dict[str, int] = {}
    for message in schema.messages.values():
        for field in message.fields:
            total += 1
            if field.type_name in SCALAR_TYPES:
                continue
            if schema.resolve_message(field.type_name, message.name):
                continue
            if schema.resolve_enum(field.type_name, message.name):
                continue
            unresolved[field.type_name] = unresolved.get(field.type_name, 0) + 1

    report = {
        "messages": len(schema.messages),
        "fields": total,
        "resolved_fields": total - sum(unresolved.values()),
        "unresolved_fields": sum(unresolved.values()),
        "unresolved_types": len(unresolved),
        "top_unresolved": sorted(unresolved.items(), key=lambda item: (-item[1], item[0]))[:20],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

"""Compare two reconstructed schema directories."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .schema import Schema


def _field_record(field) -> dict[str, Any]:
    return {
        "name": field.name,
        "number": field.number,
        "type": field.type_name,
        "label": field.label,
    }


def diff_schemas(old: Schema, new: Schema) -> dict[str, Any]:
    old_names = set(old.messages)
    new_names = set(new.messages)
    result: dict[str, Any] = {
        "summary": {},
        "messages_added": sorted(new_names - old_names),
        "messages_removed": sorted(old_names - new_names),
        "messages_changed": {},
        "enums_added": sorted(set(new.enums) - set(old.enums)),
        "enums_removed": sorted(set(old.enums) - set(new.enums)),
        "enums_changed": {},
        "services_added": sorted(set(new.services) - set(old.services)),
        "services_removed": sorted(set(old.services) - set(new.services)),
        "services_changed": {},
    }

    for name in sorted(old_names & new_names):
        before = old.messages[name]
        after = new.messages[name]
        before_fields = {field.number: field for field in before.fields}
        after_fields = {field.number: field for field in after.fields}
        added = [_field_record(after_fields[number]) for number in sorted(set(after_fields) - set(before_fields))]
        removed = [_field_record(before_fields[number]) for number in sorted(set(before_fields) - set(after_fields))]
        changed = []
        for number in sorted(set(before_fields) & set(after_fields)):
            old_field = before_fields[number]
            new_field = after_fields[number]
            old_record = _field_record(old_field)
            new_record = _field_record(new_field)
            if old_record != new_record:
                changed.append({"before": old_record, "after": new_record})
        if added or removed or changed:
            result["messages_changed"][name] = {
                "fields_added": added,
                "fields_removed": removed,
                "fields_changed": changed,
            }

    for name in sorted(set(old.enums) & set(new.enums)):
        before_values = old.enums[name].values
        after_values = new.enums[name].values
        added = {
            str(number): after_values[number]
            for number in sorted(set(after_values) - set(before_values))
        }
        removed = {
            str(number): before_values[number]
            for number in sorted(set(before_values) - set(after_values))
        }
        renamed = {
            str(number): {"before": before_values[number], "after": after_values[number]}
            for number in sorted(set(before_values) & set(after_values))
            if before_values[number] != after_values[number]
        }
        if added or removed or renamed:
            result["enums_changed"][name] = {
                "values_added": added,
                "values_removed": removed,
                "values_renamed": renamed,
            }

    for name in sorted(set(old.services) & set(new.services)):
        before_rpcs = {rpc[0]: rpc for rpc in old.services[name].rpcs}
        after_rpcs = {rpc[0]: rpc for rpc in new.services[name].rpcs}
        added = [
            {"name": rpc[0], "request": rpc[1], "response": rpc[2]}
            for rpc in (after_rpcs[key] for key in sorted(set(after_rpcs) - set(before_rpcs)))
        ]
        removed = [
            {"name": rpc[0], "request": rpc[1], "response": rpc[2]}
            for rpc in (before_rpcs[key] for key in sorted(set(before_rpcs) - set(after_rpcs)))
        ]
        changed = []
        for key in sorted(set(before_rpcs) & set(after_rpcs)):
            if before_rpcs[key] != after_rpcs[key]:
                changed.append(
                    {
                        "name": key,
                        "before": {"request": before_rpcs[key][1], "response": before_rpcs[key][2]},
                        "after": {"request": after_rpcs[key][1], "response": after_rpcs[key][2]},
                    }
                )
        if added or removed or changed:
            result["services_changed"][name] = {
                "rpcs_added": added,
                "rpcs_removed": removed,
                "rpcs_changed": changed,
            }

    result["summary"] = {
        "messages_added": len(result["messages_added"]),
        "messages_removed": len(result["messages_removed"]),
        "messages_changed": len(result["messages_changed"]),
        "enums_added": len(result["enums_added"]),
        "enums_removed": len(result["enums_removed"]),
        "enums_changed": len(result["enums_changed"]),
        "services_added": len(result["services_added"]),
        "services_removed": len(result["services_removed"]),
        "services_changed": len(result["services_changed"]),
    }
    result["has_changes"] = any(result["summary"].values())
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="antigravity-diff",
        description="Compare two directories of reconstructed .proto descriptors.",
    )
    parser.add_argument("old", type=Path, help="Old schema directory")
    parser.add_argument("new", type=Path, help="New schema directory")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args(argv)

    try:
        old = Schema.load(args.old)
        new = Schema.load(args.new)
    except (OSError, ValueError) as error:
        print(f"error: {error}")
        return 2

    report = diff_schemas(old, new)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(json.dumps(report["summary"], indent=2))
        if not report["has_changes"]:
            print("No schema changes detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

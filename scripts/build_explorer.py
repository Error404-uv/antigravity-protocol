#!/usr/bin/env python3
"""Build the static GitHub Pages explorer data from the protocol schema."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from antigravity_protocol.schema import SCALAR_TYPES, Schema

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_DIR = ROOT / "protocol"
DOCS_DIR = ROOT / "docs"


def field_kind(schema: Schema, field, message_name: str) -> str:
    if field.type_name in SCALAR_TYPES:
        return "scalar"
    if schema.resolve_message(field.type_name, message_name):
        return "message"
    if schema.resolve_enum(field.type_name, message_name):
        return "enum"
    return "unresolved"


def _file_packages(schema: Schema) -> dict[str, str]:
    packages = {}
    for source in schema.files:
        package = ""
        for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
            match = re.match(r"^package\s+([\w.]+)\s*;", line.strip())
            if match:
                package = match.group(1)
                break
        packages[source.name] = package
    return packages


def build_payload(schema: Schema) -> dict:
    packages_by_file = _file_packages(schema)
    messages = []
    for name in sorted(schema.messages):
        message = schema.messages[name]
        messages.append(
            {
                "name": name,
                "package": packages_by_file.get(message.source_file, ""),
                "source": message.source_file,
                "fields": [
                    {
                        "name": field.name,
                        "number": field.number,
                        "type": field.type_name,
                        "label": field.label,
                        "kind": field_kind(schema, field, name),
                    }
                    for field in message.fields
                ],
            }
        )

    enums = []
    for name in sorted(schema.enums):
        enum = schema.enums[name]
        enums.append(
            {
                "name": name,
                "package": packages_by_file.get(enum.source_file, ""),
                "source": enum.source_file,
                "values": [
                    {"name": value_name, "number": number}
                    for number, value_name in sorted(enum.values.items())
                ],
            }
        )

    services = []
    for name in sorted(schema.services):
        service = schema.services[name]
        services.append(
            {
                "name": name,
                "package": packages_by_file.get(service.source_file, ""),
                "source": service.source_file,
                "rpcs": [
                    {"name": rpc_name, "request": request, "response": response}
                    for rpc_name, request, response in service.rpcs
                ],
            }
        )

    return {
        "schema_version": "0.1.0",
        "stats": {
            "files": len(schema.files),
            "messages": len(messages),
            "fields": sum(len(message["fields"]) for message in messages),
            "enums": len(enums),
            "services": len(services),
            "rpcs": sum(len(service["rpcs"]) for service in services),
        },
        "packages": sorted({message["package"] for message in messages if message["package"]}),
        "messages": messages,
        "enums": enums,
        "services": services,
    }


def main() -> None:
    schema = Schema.load(PROTOCOL_DIR)
    payload = build_payload(schema)

    DOCS_DIR.mkdir(exist_ok=True)
    protocol_out = DOCS_DIR / "protocol"
    if protocol_out.exists():
        shutil.rmtree(protocol_out)
    protocol_out.mkdir()
    for source in schema.files:
        shutil.copy2(source, protocol_out / source.name)

    (DOCS_DIR / "schema.json").write_bytes(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    (DOCS_DIR / ".nojekyll").write_bytes(b"")
    print(
        f"Explorer data: {payload['stats']} -> {DOCS_DIR / 'schema.json'}"
    )


if __name__ == "__main__":
    main()

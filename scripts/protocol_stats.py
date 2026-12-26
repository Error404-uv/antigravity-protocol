#!/usr/bin/env python3
"""Report structural statistics for the published protocol descriptors."""

import argparse
import json
import re
from pathlib import Path

MESSAGE_RE = re.compile(r"^\s*message\s+\w+", re.MULTILINE)
ENUM_RE = re.compile(r"^\s*enum\s+\w+", re.MULTILINE)
SERVICE_RE = re.compile(r"^\s*service\s+\w+", re.MULTILINE)
RPC_RE = re.compile(r"^\s*rpc\s+\w+", re.MULTILINE)
FIELD_RE = re.compile(r"^\s*(?:optional|repeated|required)\s+[^\n=]+=", re.MULTILINE)


def collect(protocol_dir: Path) -> dict:
    files = sorted(
        path for path in protocol_dir.iterdir()
        if path.is_file() and path.name.endswith((".proto", ".proto.txt"))
    )
    totals = {"files": len(files), "messages": 0, "enums": 0, "services": 0, "rpcs": 0, "fields": 0}
    per_file = {}

    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        stats = {
            "messages": len(MESSAGE_RE.findall(text)),
            "enums": len(ENUM_RE.findall(text)),
            "services": len(SERVICE_RE.findall(text)),
            "rpcs": len(RPC_RE.findall(text)),
            "fields": len(FIELD_RE.findall(text)),
        }
        per_file[path.name] = stats
        for key, value in stats.items():
            totals[key] += value

    return {"totals": totals, "files": per_file}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "protocol",
        help="Directory containing .proto or .proto.txt files",
    )
    parser.add_argument("--json", action="store_true", help="Emit the complete per-file report")
    args = parser.parse_args()

    report = collect(args.dir)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(json.dumps(report["totals"], indent=2))


if __name__ == "__main__":
    main()

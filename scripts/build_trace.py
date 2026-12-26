#!/usr/bin/env python3
"""Generate a synthetic end-to-end read-file hook trace."""

import json
from pathlib import Path


def varint(value: int) -> bytes:
    output = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            output.append(byte | 0x80)
        else:
            output.append(byte)
            return bytes(output)


def field(number: int, wire_type: int, payload: bytes | int) -> bytes:
    tag = varint((number << 3) | wire_type)
    if wire_type == 0:
        return tag + varint(int(payload))
    raw = bytes(payload)
    return tag + varint(len(raw)) + raw


def text_field(number: int, text: str) -> bytes:
    return field(number, 2, text.encode("utf-8"))


def main() -> None:
    root = Path(__file__).resolve().parent.parent / "examples" / "trace"
    root.mkdir(parents=True, exist_ok=True)

    tool_call = text_field(1, "read_file")
    common = (
        text_field(1, "conv-demo")
        + text_field(2, "file:///workspace")
        + text_field(6, "gemini-3.8-flash")
    )
    pre_tool_args = field(1, 2, tool_call) + field(2, 0, 0)
    pre_tool = field(2, 2, pre_tool_args) + field(6, 2, common)

    post_tool = (
        field(2, 2, tool_call)
        + text_field(4, "export const demo = true;\n")
    )

    step_outline = (
        field(1, 0, 1)
        + text_field(2, "read_file")
        + text_field(3, '{"path":"src/main.ts"}')
    )

    fixtures = {
        "01-pre-tool.bin": pre_tool,
        "02-tool-result.bin": post_tool,
        "03-step-outline.bin": step_outline,
    }
    for name, payload in fixtures.items():
        (root / name).write_bytes(payload)

    manifest = {
        "name": "read-file-end-to-end",
        "description": "Synthetic hook and trajectory messages for a single read_file tool step.",
        "steps": [
            {
                "file": "01-pre-tool.bin",
                "type": "exa.hooks_pb.HookArgs",
                "phase": "before_tool",
                "label": "Pre-tool hook requests read_file",
            },
            {
                "file": "02-tool-result.bin",
                "type": "exa.hooks_pb.PostToolHookArgs",
                "phase": "after_tool",
                "label": "Tool returns file content",
            },
            {
                "file": "03-step-outline.bin",
                "type": "exa.cortex_pb.CortexStepOutline",
                "phase": "trajectory_step",
                "label": "Cascade records the step",
            },
        ],
    }
    (root / "manifest.json").write_bytes(
        (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    )
    print(f"Wrote trace fixtures to {root}")


if __name__ == "__main__":
    main()

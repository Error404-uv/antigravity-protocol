#!/usr/bin/env python3
"""Generate small synthetic protobuf fixtures used by the examples and tests."""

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
    if wire_type == 2:
        raw = bytes(payload)
        return tag + varint(len(raw)) + raw
    raise ValueError(f"unsupported example wire type: {wire_type}")


def text_field(number: int, text: str) -> bytes:
    return field(number, 2, text.encode("utf-8"))


def build_timestamp() -> bytes:
    return field(1, 0, 300) + field(2, 0, 128)


def build_hook_tool_call() -> bytes:
    return text_field(1, "read_file")


def build_cascade_config() -> bytes:
    return (
        field(6, 0, 1)
        + field(12, 2, b"file:///workspace")
        + field(12, 2, b"file:///workspace/src")
    )


def build_hook_args() -> bytes:
    common = (
        text_field(1, "conv-123")
        + text_field(2, "file:///workspace")
        + text_field(6, "gemini-3.8-flash")
        + field(7, 0, 0)
    )
    return field(6, 2, common)


def main() -> None:
    root = Path(__file__).resolve().parent.parent / "examples"
    root.mkdir(exist_ok=True)
    fixtures = {
        "timestamp.bin": build_timestamp(),
        "hook_tool_call.bin": build_hook_tool_call(),
        "cascade_config.bin": build_cascade_config(),
        "hook_args.bin": build_hook_args(),
    }
    for name, payload in fixtures.items():
        (root / name).write_bytes(payload)
    timestamp = fixtures["timestamp.bin"]
    (root / "grpc_timestamp.frame").write_bytes(
        b"\x00" + len(timestamp).to_bytes(4, "big") + timestamp
    )
    print(f"Wrote {len(fixtures) + 1} synthetic fixtures to {root}")


if __name__ == "__main__":
    main()

"""Protobuf wire-format decoder driven by the reconstructed schema."""

from __future__ import annotations

import base64
import struct
from dataclasses import dataclass
from typing import Any, Iterator

from .schema import SCALAR_TYPES, FieldDef, MessageDef, Schema

VARINT_TYPES = {"int32", "int64", "uint32", "uint64", "sint32", "sint64", "bool"}
FIXED64_TYPES = {"double", "fixed64", "sfixed64"}
FIXED32_TYPES = {"float", "fixed32", "sfixed32"}
LENGTH_TYPES = {"string", "bytes"}


class DecodeError(ValueError):
    """Raised when the input is not a valid supported protobuf payload."""


@dataclass(frozen=True)
class RawField:
    number: int
    wire_type: int
    value: int | bytes


def _read_varint(data: bytes, position: int) -> tuple[int, int]:
    result = 0
    shift = 0
    for _ in range(10):
        if position >= len(data):
            raise DecodeError("truncated varint")
        byte = data[position]
        position += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            if result > 0xFFFFFFFFFFFFFFFF:
                raise DecodeError("varint overflows 64 bits")
            return result, position
        shift += 7
    raise DecodeError("varint is longer than 10 bytes")


def _read_exact(data: bytes, position: int, length: int) -> bytes:
    end = position + length
    if length < 0 or end > len(data):
        raise DecodeError(
            f"truncated value at byte {position}: need {length}, have {len(data) - position}"
        )
    return data[position:end]


def iter_fields(data: bytes) -> Iterator[RawField]:
    position = 0
    while position < len(data):
        tag, position = _read_varint(data, position)
        if tag == 0:
            raise DecodeError("field tag cannot be zero")
        number = tag >> 3
        wire_type = tag & 0x07
        if number == 0:
            raise DecodeError("field number cannot be zero")

        if wire_type == 0:
            value, position = _read_varint(data, position)
        elif wire_type == 1:
            value = int.from_bytes(_read_exact(data, position, 8), "little")
            position += 8
        elif wire_type == 2:
            length, position = _read_varint(data, position)
            value = _read_exact(data, position, length)
            position += length
        elif wire_type == 5:
            value = int.from_bytes(_read_exact(data, position, 4), "little")
            position += 4
        else:
            raise DecodeError(f"unsupported wire type {wire_type} for field {number}")

        yield RawField(number=number, wire_type=wire_type, value=value)


def _zigzag(value: int) -> int:
    return (value >> 1) ^ -(value & 1)


def _signed(value: int, bits: int) -> int:
    mask = (1 << bits) - 1
    value &= mask
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def _raw_payload(payload: bytes, preview: int = 48) -> dict[str, Any]:
    return {
        "length": len(payload),
        "hex": payload[:preview].hex(),
        "truncated": len(payload) > preview,
    }


def _decode_scalar(
    field: FieldDef,
    wire_type: int,
    raw: int | bytes,
    schema: Schema,
    context: str | None,
) -> Any:
    type_name = field.type_name

    if type_name in SCALAR_TYPES:
        if type_name in VARINT_TYPES:
            if wire_type != 0 or not isinstance(raw, int):
                raise _wire_mismatch(field, wire_type)
            if type_name == "bool":
                return bool(raw)
            if type_name in {"sint32", "sint64"}:
                return _zigzag(raw)
            if type_name == "int32":
                return _signed(raw, 32)
            if type_name == "int64":
                return _signed(raw, 64)
            return raw

        if type_name in FIXED64_TYPES:
            if wire_type != 1 or not isinstance(raw, int):
                raise _wire_mismatch(field, wire_type)
            packed = raw.to_bytes(8, "little")
            return struct.unpack("<d", packed)[0] if type_name == "double" else raw

        if type_name in FIXED32_TYPES:
            if wire_type != 5 or not isinstance(raw, int):
                raise _wire_mismatch(field, wire_type)
            packed = raw.to_bytes(4, "little")
            return struct.unpack("<f", packed)[0] if type_name == "float" else raw

        if type_name == "string":
            if wire_type != 2 or not isinstance(raw, bytes):
                raise _wire_mismatch(field, wire_type)
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return {
                    "_invalid_utf8": True,
                    "base64": base64.b64encode(raw).decode("ascii"),
                    "length": len(raw),
                }

        if type_name == "bytes":
            if wire_type != 2 or not isinstance(raw, bytes):
                raise _wire_mismatch(field, wire_type)
            return {
                "base64": base64.b64encode(raw).decode("ascii"),
                "length": len(raw),
            }

    enum_def = schema.resolve_enum(type_name, context)
    if enum_def is not None:
        if wire_type != 0 or not isinstance(raw, int):
            raise _wire_mismatch(field, wire_type)
        return enum_def.values.get(raw, raw)

    message_def = schema.resolve_message(type_name, context)
    if message_def is not None:
        if wire_type != 2 or not isinstance(raw, bytes):
            raise _wire_mismatch(field, wire_type)
        return _decode_message(raw, message_def, schema, depth=0)

    if wire_type == 2 and isinstance(raw, bytes):
        return {
            "_unknown_type": type_name,
            "payload": _raw_payload(raw),
        }
    raise _wire_mismatch(field, wire_type)


def _wire_mismatch(field: FieldDef, wire_type: int) -> DecodeError:
    return DecodeError(
        f"field {field.name} ({field.number}) expects a different wire type, got {wire_type}"
    )


def _is_packable(field: FieldDef, schema: Schema, context: str) -> bool:
    if field.type_name in LENGTH_TYPES:
        return False
    if field.type_name in SCALAR_TYPES:
        return True
    return schema.resolve_enum(field.type_name, context) is not None


def _decode_packed(
    payload: bytes,
    field: FieldDef,
    schema: Schema,
    context: str,
) -> list[Any]:
    values: list[Any] = []
    position = 0
    if field.type_name in FIXED64_TYPES:
        while position < len(payload):
            raw = int.from_bytes(_read_exact(payload, position, 8), "little")
            position += 8
            values.append(_decode_scalar(field, 1, raw, schema, context))
        return values
    if field.type_name in FIXED32_TYPES:
        while position < len(payload):
            raw = int.from_bytes(_read_exact(payload, position, 4), "little")
            position += 4
            values.append(_decode_scalar(field, 5, raw, schema, context))
        return values

    while position < len(payload):
        raw, position = _read_varint(payload, position)
        values.append(_decode_scalar(field, 0, raw, schema, context))
    return values


def _decode_message(
    data: bytes,
    message_def: MessageDef,
    schema: Schema,
    depth: int,
) -> dict[str, Any]:
    if depth > 64:
        raise DecodeError("message nesting exceeds 64 levels")

    output: dict[str, Any] = {}
    unknown: list[dict[str, Any]] = []

    for raw_field in iter_fields(data):
        field = message_def.field_by_number(raw_field.number)
        if field is None:
            if isinstance(raw_field.value, bytes):
                unknown_value: Any = _raw_payload(raw_field.value)
            else:
                unknown_value = raw_field.value
            unknown.append(
                {
                    "field": raw_field.number,
                    "wire_type": raw_field.wire_type,
                    "value": unknown_value,
                }
            )
            continue

        if (
            field.repeated
            and raw_field.wire_type == 2
            and isinstance(raw_field.value, bytes)
            and _is_packable(field, schema, message_def.name)
        ):
            values = _decode_packed(
                raw_field.value, field, schema, message_def.name
            )
            output.setdefault(field.name, []).extend(values)
            continue

        type_name = field.type_name
        if type_name in SCALAR_TYPES:
            value = _decode_scalar(
                field, raw_field.wire_type, raw_field.value, schema, message_def.name
            )
        elif schema.resolve_enum(type_name, message_def.name) is not None:
            value = _decode_scalar(
                field, raw_field.wire_type, raw_field.value, schema, message_def.name
            )
        else:
            nested = schema.resolve_message(type_name, message_def.name)
            if nested is not None and raw_field.wire_type == 2 and isinstance(raw_field.value, bytes):
                value = _decode_message(raw_field.value, nested, schema, depth + 1)
            else:
                value = _decode_scalar(
                    field,
                    raw_field.wire_type,
                    raw_field.value,
                    schema,
                    message_def.name,
                )

        if field.repeated:
            output.setdefault(field.name, []).append(value)
        else:
            output[field.name] = value

    if unknown:
        output["_unknown_fields"] = unknown
    return output


def decode_message(
    data: bytes | bytearray | memoryview,
    type_name: str,
    schema: Schema,
) -> dict[str, Any]:
    """Decode one protobuf message using a named message definition."""

    message_def = schema.message(type_name)
    payload = bytes(data)
    if not payload:
        return {}
    return _decode_message(payload, message_def, schema, depth=0)

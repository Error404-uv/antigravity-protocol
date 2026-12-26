"""Heuristic message-type detection for unknown protobuf payloads."""

from __future__ import annotations

from dataclasses import dataclass

from .schema import SCALAR_TYPES, MessageDef, Schema
from .wire import (
    FIXED32_TYPES,
    FIXED64_TYPES,
    LENGTH_TYPES,
    DecodeError,
    iter_fields,
)

VARINT_TYPES = {"int32", "int64", "uint32", "uint64", "sint32", "sint64", "bool"}


@dataclass(frozen=True)
class Detection:
    type_name: str
    score: float
    known_fields: int
    unknown_fields: int
    coverage: float


def _field_score(
    data: bytes,
    message: MessageDef,
    schema: Schema,
    depth: int,
) -> tuple[float, int, int, float] | None:
    if depth > 8:
        return None

    known = 0.0
    unknown = 0
    semantic = 0.0

    for raw in iter_fields(data):
        field = message.field_by_number(raw.number)
        if field is None:
            unknown += 1
            continue

        known += 1.0
        type_name = field.type_name

        if field.repeated and raw.wire_type == 2 and isinstance(raw.value, bytes):
            if type_name in LENGTH_TYPES:
                if type_name == "string":
                    try:
                        if raw.value.decode("utf-8"):
                            semantic += 1
                    except UnicodeDecodeError:
                        return None
                continue
            if type_name in SCALAR_TYPES:
                semantic += 0.5
                continue
            if schema.resolve_enum(type_name, message.name):
                semantic += 0.5
                continue

        if type_name in VARINT_TYPES:
            if raw.wire_type != 0 or not isinstance(raw.value, int):
                return None
            if type_name == "bool":
                semantic += 1 if raw.value in (0, 1) else -1
            continue

        if type_name in FIXED64_TYPES:
            if raw.wire_type != 1:
                return None
            continue

        if type_name in FIXED32_TYPES:
            if raw.wire_type != 5:
                return None
            continue

        if type_name == "string":
            if raw.wire_type != 2 or not isinstance(raw.value, bytes):
                return None
            try:
                text = raw.value.decode("utf-8")
            except UnicodeDecodeError:
                return None
            if text:
                semantic += 1 if text.isprintable() else -1
            continue

        if type_name == "bytes":
            if raw.wire_type != 2:
                return None
            continue

        enum_def = schema.resolve_enum(type_name, message.name)
        if enum_def is not None:
            if raw.wire_type != 0 or not isinstance(raw.value, int):
                return None
            if raw.value in enum_def.values:
                semantic += 1.5
            continue

        nested = schema.resolve_message(type_name, message.name)
        if nested is not None:
            if raw.wire_type != 2 or not isinstance(raw.value, bytes):
                return None
            child = _field_score(raw.value, nested, schema, depth + 1)
            if child is None:
                return None
            child_known, child_unknown, child_semantic, _ = child
            known += child_known * 0.5
            unknown += child_unknown
            semantic += child_semantic * 0.5
            continue

        # Synthetic map-entry types in the public render do not define their
        # key/value message, so they remain valid but contribute little.
        if raw.wire_type == 2:
            semantic -= 0.5
        else:
            return None

    return known, unknown, semantic, (known / (known + unknown)) if known + unknown else 0.0


def detect_message(data: bytes, schema: Schema, limit: int = 5) -> list[Detection]:
    """Return ranked guesses; callers must treat these as heuristic."""

    if not data:
        return []

    results: list[Detection] = []
    for message in schema.messages.values():
        try:
            score_data = _field_score(data, message, schema, depth=0)
        except DecodeError:
            continue
        if score_data is None:
            continue
        known, unknown, semantic, coverage = score_data
        if known <= 0:
            continue
        score = (
            coverage * 100.0
            + min(known, 60.0) * 2.0
            + semantic * 3.0
            - unknown * 12.0
            - len(message.fields) * 0.1
        )
        # Well-known scalar wrappers are common standalone roots. This is a
        # small prior, not a correctness claim; --type remains authoritative.
        if message.name.startswith("google.protobuf."):
            score += 12.0
        results.append(
            Detection(
                type_name=message.name,
                score=round(score, 2),
                known_fields=int(known),
                unknown_fields=unknown,
                coverage=round(coverage, 3),
            )
        )

    results.sort(key=lambda candidate: (-candidate.score, candidate.type_name))
    return results[: max(1, limit)]

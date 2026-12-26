"""Parser for the rendered .proto text files published in this repository."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SCALAR_TYPES = frozenset(
    {
        "double",
        "float",
        "int32",
        "int64",
        "uint32",
        "uint64",
        "sint32",
        "sint64",
        "fixed32",
        "fixed64",
        "sfixed32",
        "sfixed64",
        "bool",
        "string",
        "bytes",
    }
)

_PACKAGE_RE = re.compile(r"^package\s+([\w.]+)\s*;")
_MESSAGE_RE = re.compile(r"^message\s+([\w.]+)\s*(\{)?\s*$")
_ENUM_RE = re.compile(r"^enum\s+([\w.]+)\s*(\{)?\s*$")
_SERVICE_RE = re.compile(r"^service\s+([\w.]+)\s*(\{)?\s*$")
_ONEOF_RE = re.compile(r"^oneof\s+\w+\s*\{")
_FIELD_RE = re.compile(
    r"^(?:(optional|repeated|required)\s+)?([.\w]+)\s+([A-Za-z_]\w*)\s*=\s*(\d+)\s*;"
)
_ENUM_VALUE_RE = re.compile(r"^([A-Za-z_]\w*)\s*=\s*(-?\d+)\s*;")
_RPC_RE = re.compile(
    r"rpc\s+([A-Za-z_]\w*)\s*\(\s*([^)]+?)\s*\)\s*returns\s*\(\s*([^)]+?)\s*\)"
)


class SchemaError(ValueError):
    """Raised when a message/enum cannot be found or a file is malformed."""


@dataclass(frozen=True)
class FieldDef:
    name: str
    number: int
    type_name: str
    label: str = "optional"

    @property
    def repeated(self) -> bool:
        return self.label == "repeated"


@dataclass
class MessageDef:
    name: str
    source_file: str = ""
    fields: list[FieldDef] = field(default_factory=list)
    _by_number: dict[int, FieldDef] = field(default_factory=dict, repr=False)
    _by_name: dict[str, FieldDef] = field(default_factory=dict, repr=False)

    def add_field(self, field_def: FieldDef) -> None:
        if field_def.number in self._by_number:
            raise SchemaError(
                f"{self.name}: duplicate field number {field_def.number}"
            )
        self.fields.append(field_def)
        self._by_number[field_def.number] = field_def
        self._by_name[field_def.name] = field_def

    def field_by_number(self, number: int) -> FieldDef | None:
        return self._by_number.get(number)

    def field_by_name(self, name: str) -> FieldDef | None:
        return self._by_name.get(name)


@dataclass(frozen=True)
class EnumDef:
    name: str
    values: dict[int, str]
    source_file: str = ""


@dataclass(frozen=True)
class ServiceDef:
    name: str
    rpcs: tuple[tuple[str, str, str], ...] = ()
    source_file: str = ""


@dataclass
class Schema:
    messages: dict[str, MessageDef]
    enums: dict[str, EnumDef]
    services: dict[str, ServiceDef]
    files: list[Path]

    @classmethod
    def load(cls, protocol_dir: Path) -> "Schema":
        protocol_dir = Path(protocol_dir)
        if not protocol_dir.is_dir():
            raise SchemaError(f"schema directory does not exist: {protocol_dir}")

        files = sorted(
            path
            for path in protocol_dir.iterdir()
            if path.is_file() and path.name.endswith((".proto", ".proto.txt"))
        )
        if not files:
            raise SchemaError(f"no .proto or .proto.txt files found in {protocol_dir}")

        messages: dict[str, MessageDef] = {}
        enums: dict[str, EnumDef] = {}
        services: dict[str, ServiceDef] = {}

        for path in files:
            _parse_file(path, messages, enums, services)

        return cls(messages=messages, enums=enums, services=services, files=files)

    def message(self, name: str) -> MessageDef:
        normalized = name.lstrip(".")
        try:
            return self.messages[normalized]
        except KeyError as error:
            suggestions = self.search(normalized, limit=5)
            suffix = f"; did you mean: {', '.join(suggestions)}" if suggestions else ""
            raise SchemaError(f"unknown message type: {normalized}{suffix}") from error

    def enum(self, name: str) -> EnumDef:
        normalized = name.lstrip(".")
        try:
            return self.enums[normalized]
        except KeyError as error:
            raise SchemaError(f"unknown enum type: {normalized}") from error

    def search(self, query: str, limit: int = 20) -> list[str]:
        needle = query.lower()
        matches = [name for name in self.messages if needle in name.lower()]
        return sorted(matches)[:limit]

    def resolve_message(self, type_name: str, context: str | None = None) -> MessageDef | None:
        for candidate in _candidates(type_name, context):
            if candidate in self.messages:
                return self.messages[candidate]
        return None

    def resolve_enum(self, type_name: str, context: str | None = None) -> EnumDef | None:
        for candidate in _candidates(type_name, context):
            if candidate in self.enums:
                return self.enums[candidate]
        return None


def _candidates(type_name: str, context: str | None) -> list[str]:
    name = type_name.lstrip(".")
    candidates = [name]
    if context:
        scope = context
        while "." in scope:
            scope = scope.rsplit(".", 1)[0]
            candidates.append(f"{scope}.{name}")
    return list(dict.fromkeys(candidates))


def _parse_file(
    path: Path,
    messages: dict[str, MessageDef],
    enums: dict[str, EnumDef],
    services: dict[str, ServiceDef],
) -> None:
    package = ""
    stack: list[tuple[str, str]] = []

    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
    ):
        line = raw_line.split("//", 1)[0].strip()
        if not line:
            continue

        package_match = _PACKAGE_RE.match(line)
        if package_match:
            package = package_match.group(1)
            continue

        message_match = _MESSAGE_RE.match(line)
        if message_match:
            parent = _nearest(stack, "message")
            name = _qualify(package, parent, message_match.group(1))
            if name in messages:
                raise SchemaError(f"{path.name}:{line_number}: duplicate message {name}")
            messages[name] = MessageDef(name=name, source_file=path.name)
            if message_match.group(2) and "}" not in line:
                stack.append(("message", name))
            continue

        enum_match = _ENUM_RE.match(line)
        if enum_match:
            parent = _nearest(stack, "message")
            name = _qualify(package, parent, enum_match.group(1))
            if name in enums:
                raise SchemaError(f"{path.name}:{line_number}: duplicate enum {name}")
            enums[name] = EnumDef(name=name, values={}, source_file=path.name)
            if enum_match.group(2) and "}" not in line:
                stack.append(("enum", name))
            continue

        service_match = _SERVICE_RE.match(line)
        if service_match:
            name = _qualify(package, None, service_match.group(1))
            rpcs: list[tuple[str, str, str]] = []
            services[name] = ServiceDef(name=name, rpcs=tuple(rpcs), source_file=path.name)
            if service_match.group(2) and "}" not in line:
                stack.append(("service", name))
            continue

        if _ONEOF_RE.match(line):
            parent = _nearest(stack, "message")
            stack.append(("oneof", parent or ""))
            continue

        if line == "}" or line.startswith("}"):
            for _ in range(line.count("}")):
                if not stack:
                    raise SchemaError(f"{path.name}:{line_number}: unmatched closing brace")
                stack.pop()
            continue

        current_kind = stack[-1][0] if stack else None
        current_name = stack[-1][1] if stack else None

        if current_kind == "enum" and current_name:
            value_match = _ENUM_VALUE_RE.match(line)
            if value_match:
                number = int(value_match.group(2))
                enum_def = enums[current_name]
                if number in enum_def.values:
                    raise SchemaError(
                        f"{path.name}:{line_number}: duplicate enum value {number} in {current_name}"
                    )
                enum_def.values[number] = value_match.group(1)
            continue

        if current_kind == "service" and current_name:
            rpc_match = _RPC_RE.search(line)
            if rpc_match:
                service_def = services[current_name]
                services[current_name] = ServiceDef(
                    name=service_def.name,
                    rpcs=service_def.rpcs
                    + ((rpc_match.group(1), rpc_match.group(2), rpc_match.group(3)),),
                    source_file=service_def.source_file,
                )
            continue

        if current_kind in {"message", "oneof"}:
            field_match = _FIELD_RE.match(line)
            if field_match:
                message = messages[current_name] if current_name in messages else None
                if message is None:
                    raise SchemaError(
                        f"{path.name}:{line_number}: field outside a named message"
                    )
                label = field_match.group(1) or "optional"
                message.add_field(
                    FieldDef(
                        name=field_match.group(3),
                        number=int(field_match.group(4)),
                        type_name=field_match.group(2),
                        label=label,
                    )
                )


def _nearest(stack: list[tuple[str, str]], kind: str) -> str | None:
    for entry_kind, name in reversed(stack):
        if entry_kind == kind and name:
            return name
    return None


def _qualify(package: str, parent: str | None, name: str) -> str:
    if name.startswith("."):
        return name.lstrip(".")
    if parent:
        return f"{parent}.{name}"
    if package:
        return f"{package}.{name}"
    return name

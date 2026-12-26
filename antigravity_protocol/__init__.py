"""Dependency-free tooling for the reconstructed Antigravity protocol."""

from .schema import EnumDef, FieldDef, MessageDef, Schema, SchemaError, ServiceDef
from .wire import DecodeError, decode_message

__all__ = [
    "DecodeError",
    "EnumDef",
    "FieldDef",
    "MessageDef",
    "Schema",
    "SchemaError",
    "ServiceDef",
    "decode_message",
]

__version__ = "0.1.0"

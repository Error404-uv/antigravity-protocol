# Changelog

## 0.1.0 — 2026-12-26

### Added

- Dependency-free protobuf decoder backed by 58 reconstructed descriptors.
- Nested message, enum, repeated, packed, signed integer, unknown-field, base64, stdin, and Connect/gRPC frame support.
- Heuristic `--auto` message-type detection with ambiguity warnings when candidates tie.
- Deterministic synthetic examples for timestamp, Cascade config, hook arguments, framed payloads, and an end-to-end hook/tool trace.
- Schema diff tool for messages, fields, enums, and services/RPCs.
- Generated TypeScript declarations and Python TypedDict type SDK.
- Static protocol explorer with search, package filtering, nested type navigation, enum inspection, services/RPC browsing, raw descriptor previews, copy actions, and deep links.
- GitHub Pages deployment workflow and generated explorer data.
- 42 unit and integration tests covering schema loading, wire decoding, examples, CLI, diffing, traces, generated types, and explorer data integrity.
- MIT license, security policy, contribution guide, and public-safety scanner.

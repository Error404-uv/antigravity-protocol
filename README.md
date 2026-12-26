# Google Antigravity IDE — Architecture & Protocol Research

<p>
  <a href="https://error404-uv.github.io/antigravity-protocol/"><img alt="Live Explorer" src="https://img.shields.io/badge/live-explorer-38e8ff?style=flat-square"></a>
  <a href="https://github.com/Error404-uv/antigravity-protocol/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Error404-uv/antigravity-protocol/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-a78bfa?style=flat-square">
  <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-56e39f?style=flat-square">
</p>

This repository contains a comprehensive architectural study and protocol reconstruction of the **Google Antigravity IDE** (Cascade / Jetski agent engine).

[**Open the live protocol explorer →**](https://error404-uv.github.io/antigravity-protocol/)

> The Pages URL becomes active after the first GitHub Pages deployment. Run locally with the command in [Protocol Explorer](#-protocol-explorer).

![Antigravity Protocol Explorer](docs/assets/explorer.png)

> **Disclaimer:** This is a research project based on static and controlled-dynamic analysis of publicly available artifacts. No proprietary source code, binary blobs, or private credentials are included in this repository. All materials are derived from observed behavior, unminified bridge logic, and structural descriptors.

## 🔍 Overview

Google Antigravity is an agentic IDE fork of VS Code that integrates a high-performance local daemon (`agy.exe`) written in Go with a sophisticated agent-loop protocol. Our research successfully mapped the entire client-daemon contract and persistence layout.

## Why This Exists

Antigravity does not publish a protocol reference for its agent transport. This repository turns recovered structural descriptors into something developers can actually browse and use:

- Inspect a payload without opening a disassembler.
- Follow message and enum relationships in the browser.
- Generate or validate code against real field names and numbers.
- Compare protocol shapes across releases.
- Study the architecture of a production agent runtime.

## Who It Is For

- AI IDE and coding-agent builders
- VS Code extension and developer-tool authors
- Protocol, interoperability, and security researchers
- Reverse-engineering learners who want an evidence-backed case study

> This is an unofficial research artifact, not a Google SDK or supported integration.

## ⚡ Quick Start

No installation or API key is required. Run from the repository root:

```bash
# Search for a message type
python3 -m antigravity_protocol --list Cascade

# Decode a protobuf payload
python3 -m antigravity_protocol \
  --type google.protobuf.Timestamp \
  --base64 "CKwCEIAB"
```

```text
type: google.protobuf.Timestamp
bytes: 6
seconds: 300
nanos: 128
```

Read a binary file and emit JSON:

```bash
python3 -m antigravity_protocol \
  --type exa.cortex_pb.CascadeConfig \
  --json payload.bin
```

Decode a realistic multi-message hook/tool trace:

```bash
python3 -m antigravity_protocol.trace examples/trace
```

Compare two schema directories:

```bash
python3 -m antigravity_protocol.diff old-schema/ protocol/ --json
```

The decoder supports nested messages, enums, repeated and packed fields, signed integers, unknown-field preservation, base64 input, stdin, and Connect/gRPC frame stripping (`--framed`). It is dependency-free and requires Python 3.10+.

**Known limitation:** the rendered descriptors reference 163 synthetic map-entry types whose key/value definitions were not emitted. Fields using those types are preserved as length-delimited raw payloads rather than silently dropped.

## 🧭 Protocol Explorer

A static, searchable explorer lives in [`docs/`](docs/). It provides message search, package filtering, nested type navigation, enum values, services/RPC browsing, raw descriptor previews, copy actions, and deep links.

Run it locally:

```bash
python3 -m http.server 8080 -d docs
# open http://localhost:8080
```

Rebuild the generated data after changing the schema:

```bash
python3 scripts/build_explorer.py
```

The included `.github/workflows/pages.yml` publishes `docs/` through GitHub Pages when the repository is pushed to GitHub.

## 🔁 Schema Diff

Compare two reconstructed descriptor directories and report added/removed
messages, field changes, enum values, and service/RPC changes:

```bash
python3 -m antigravity_protocol.diff old/ protocol/
python3 -m antigravity_protocol.diff old/ protocol/ --json
```

## 🧵 End-to-End Trace

[`examples/trace/`](examples/trace/) contains a deterministic synthetic
`read_file` workflow spanning hook request, tool result, and Cascade trajectory
step messages:

```bash
python3 -m antigravity_protocol.trace examples/trace
```

The manifest controls type, phase, and label for every payload, so the same
tooling can render a sequence of captured messages without embedding a custom
format.

## 🧬 Generated Type SDK

[`sdk/`](sdk/) contains generated TypeScript declarations and Python TypedDicts
for every message and enum:

```bash
python3 scripts/generate_sdk.py
```

These are type definitions for the decoder's JSON output, not a service client.
See [`sdk/README.md`](sdk/README.md) for import examples.

## 📂 Repository Structure

- **[protocol/](protocol/)**: 58 reconstructed `.proto` files containing 2,882 named messages, 9,286 fields, 356 enums, 662 RPCs, and 16 services. These are structural wire contracts extracted from embedded descriptors.
- **[antigravity_protocol/](antigravity_protocol/)**: Dependency-free schema parser, protobuf wire decoder, heuristic type detection, and CLI.
- **[docs/](docs/)**: Static protocol explorer and generated `schema.json`.
- **[examples/](examples/)**: Deterministic synthetic fixtures and a three-step end-to-end trace.
- **[sdk/](sdk/)**: Generated TypeScript and Python type definitions.
- **[tests/](tests/)**: Unit tests covering schema loading, nested messages, enums, packed fields, framed input, examples, diffing, traces, generated types, and CLI behavior.
- **[reports/](reports/)**: 
    - `RE-REPORT.md`: A 15-section final report covering architecture, security posture, and network egress findings.
    - `CODE-MAP.md`: A layer-by-layer index of the IDE's components.
    - `RECOVERED-SYMBOLS.txt`: 30,703 recovered Go symbol names providing insights into internal namespaces.
- **[scripts/](scripts/)**: Reproducible protocol statistics and safety-check utilities.

### Decoder Tests

```bash
python3 -m unittest discover -s tests -v
python3 scripts/safety_check.py
```

## 🛡️ Key Findings

1. **Protocol Asymmetry**: While application logic is heavily minified, the underlying **Connect-RPC + Protobuf** protocol remains structural and was recovered with ~95% fidelity.
2. **Security Posture**: The IDE utilizes a custom dialer that ignores environment proxies (`HTTPS_PROXY`), indicating a hardened anti-MITM stance.
3. **Persistence Design**: Agent "Cascades" utilize a dual-root persistence scheme with SQLite-backed conversation stores and binary-sidecar trajectory artifacts.
4. **Agent Bridge**: The frontend-to-daemon bridge uses unminified JS in core components, allowing for full recovery of the tool-call and HITL (Human-in-the-loop) orchestration logic.

## 🚀 Reimplementation Feasibility

Our research concludes that a high-fidelity open-source alternative is architecturally specified by these findings. Key components for a clone include:
- A secure local daemon for sandbox orchestration.
- Implementation of the observed "Interactions" protocol.
- Integration of public model APIs (e.g., Gemini, Claude, DeepSeek) as a backend substitute.

## Scope & Ethics

This is independent, unofficial research and is not affiliated with or endorsed by Google. The repository contains no proprietary binaries, original vendor source, credentials, API keys, authentication material, or user conversation data. Protocol material is limited to structural descriptors for interoperability and security research. No authentication bypass or service-access client is provided.

---
*Independent security research. Google Antigravity and related marks belong to their respective owners.*

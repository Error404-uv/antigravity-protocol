# Synthetic Fixtures

These files are handcrafted protobuf payloads for demos and tests. They contain
no captured user data and are not recordings from a live Antigravity session.

| File | Type | Purpose |
|---|---|---|
| `timestamp.bin` | `google.protobuf.Timestamp` | Basic varint decoding |
| `cascade_config.bin` | `exa.cortex_pb.CascadeConfig` | Repeated strings and booleans |
| `hook_args.bin` | `exa.hooks_pb.HookArgs` | Nested hook payload |
| `hook_tool_call.bin` | `exa.hooks_pb.HookToolCall` | Tool-call name field |
| `grpc_timestamp.frame` | `google.protobuf.Timestamp` | 5-byte Connect/gRPC frame |

Regenerate deterministically:

```bash
python3 scripts/build_examples.py
```

Decode:

```bash
python3 -m antigravity_protocol \
  --type exa.cortex_pb.CascadeConfig \
  --json examples/cascade_config.bin

python3 -m antigravity_protocol \
  --type google.protobuf.Timestamp \
  --framed \
  --json examples/grpc_timestamp.frame
```

Auto-detect when the type is unknown. Results are ranked guesses, not facts:

```bash
python3 -m antigravity_protocol --auto examples/hook_args.bin
```

If two candidates share the top score, the CLI labels the result ambiguous and
requires `--type` for an authoritative decode.

## End-to-End Trace

`examples/trace/` contains a three-step synthetic `read_file` workflow. Decode it with:

```bash
python3 -m antigravity_protocol.trace examples/trace
```

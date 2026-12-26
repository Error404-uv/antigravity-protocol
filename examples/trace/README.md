# End-to-End Trace Example

This is a deterministic synthetic trace of one `read_file` step, assembled from
real reconstructed message types:

1. `exa.hooks_pb.HookArgs` — pre-tool hook requesting `read_file`
2. `exa.hooks_pb.PostToolHookArgs` — tool result
3. `exa.cortex_pb.CortexStepOutline` — recorded Cascade step

No real conversation, path, or captured user data is present.

Decode the timeline:

```bash
python3 -m antigravity_protocol.trace examples/trace
python3 -m antigravity_protocol.trace examples/trace --json
```

Regenerate deterministically:

```bash
python3 scripts/build_trace.py
```

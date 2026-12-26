# Generated Type SDK

Generated from the reconstructed descriptors by `scripts/generate_sdk.py`.

These are **type definitions**, not a runtime client. Use them to type the JSON
produced by `antigravity_protocol.decode_message` or by another compatible
protobuf runtime.

## TypeScript

```ts
import type { A_exa_cortex_pb_CascadeConfig } from "./sdk/typescript/antigravity";

const config = decodedJson as A_exa_cortex_pb_CascadeConfig;
```

Every message becomes `A_` plus its fully qualified name with punctuation
replaced by `_`. Enum aliases are string literal unions with a numeric fallback.

## Python

```python
from sdk.python.antigravity_types import A_google_protobuf_Timestamp

timestamp: A_google_protobuf_Timestamp  # TypedDict, total=False
```

All TypedDict classes are optional because protobuf fields may be omitted.
Unresolved synthetic map-entry types are typed as `Any` / `unknown`.

Regenerate:

```bash
python3 scripts/generate_sdk.py
```

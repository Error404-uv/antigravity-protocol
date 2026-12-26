# Scripts

Both utilities are dependency-free and operate only on files in this repository.

```bash
python scripts/protocol_stats.py
python scripts/safety_check.py
```

- `protocol_stats.py` counts protocol files, messages, enums, services, RPCs, and fields.
- `schema_audit.py` reports field types that resolve to messages/enums and the small set preserved as raw map-entry payloads.
- `safety_check.py` fails if credentials, personal Windows paths, internal project names, or star-begging text are present.

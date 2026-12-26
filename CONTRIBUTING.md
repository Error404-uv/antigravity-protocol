# Contributing

Issues and pull requests that improve the decoder, schema coverage, tests, or documentation are welcome.

## Guidelines

- Do not submit proprietary binaries, vendor source, credentials, API keys, captured personal data, or authentication material.
- Do not add clients that access third-party services or bypass authentication.
- Include a regression test for decoder bugs.
- Keep the decoder dependency-free and compatible with Python 3.10+.
- Run both checks before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
python3 scripts/safety_check.py
```

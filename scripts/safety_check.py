#!/usr/bin/env python3
"""Fail when the public tree contains credentials, personal paths, or internal names."""

import argparse
import re
from pathlib import Path

SECRET_PATTERNS = {
    "aws_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "github_token": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    "openai_key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "slack_token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}
INTERNAL_PATTERNS = {
    "windows_user_path": re.compile(r"C:\\Users\\[^\\\s]+", re.IGNORECASE),
    "star_begging": re.compile(r"(?i)please\s+star|buy\s+stars|fake\s+stars"),
}

TEXT_SUFFIXES = {".md", ".txt", ".json", ".py", ".yml", ".yaml", ".toml", ".proto"}


def scan(root: Path) -> list[str]:
    findings = []
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if path.resolve() == Path(__file__).resolve():
            continue
        relative = path.relative_to(root)
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as error:
            findings.append(f"{relative}: unreadable: {error}")
            continue

        for number, line in enumerate(lines, start=1):
            for label, pattern in {**SECRET_PATTERNS, **INTERNAL_PATTERNS}.items():
                if pattern.search(line):
                    findings.append(f"{relative}:{number}: {label}")
    return findings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()

    findings = scan(args.root)
    if findings:
        print("Public-safety check failed:")
        print("\n".join(findings))
        raise SystemExit(1)

    print("Public-safety check passed: no credentials, personal paths, or star-begging text found.")


if __name__ == "__main__":
    main()

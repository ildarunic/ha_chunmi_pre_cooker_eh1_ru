#!/usr/bin/env python3
"""Offline validation for the public repository.

Checks:
  * JSON files parse and manifests have the required keys;
  * Python files compile;
  * Lovelace/GitHub YAML files parse;
  * tracked files do not look like they contain tokens or real LAN addresses;
  * local/ is ignored and not tracked;
  * README screenshot links resolve.

Run from the repository root:
  python scripts/validate_repo.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent

BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".bin",
    ".exe", ".zip", ".gz", ".7z", ".pdf", ".woff", ".woff2",
}

SECRET_PATTERNS = [
    # Real private IPv4 addresses. Subnet broadcast addresses used by the
    # integration's discovery code are allowed.
    (re.compile(r"\b(?:10\.\d{1,3}|192\.168\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3})\.\d{1,3}\b"), "private IPv4"),
    # Xiaomi auth file values (field names in docs are fine; values are not).
    (re.compile(r'"(?:passToken|serviceToken|ssecurity)"\s*:\s*"[^"]{8,}"'), "auth token value"),
    # Home Assistant long-lived token / JWT.
    (re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]{20,}"), "bearer token"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "JWT"),
    # ha.env style values.
    (re.compile(r"(?m)^\s*HA_TOKEN\s*=\s*[A-Za-z0-9._~+/=-]{20,}\s*$"), "HA_TOKEN in env file"),
]

ALLOWED_IPV4 = {
    "192.168.0.255",   # generic subnet broadcast in discovery code
    "192.168.1.255",
    "192.168.31.255",
    "255.255.255.255",
}

errors: list[str] = []
warnings: list[str] = []


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        ).stdout
        names = [n for n in out.decode("utf-8", "replace").split("\0") if n]
        return [ROOT / name for name in names]
    except Exception:
        return [
            p
            for p in ROOT.rglob("*")
            if p.is_file()
            and ".git" not in p.parts
            and "local" not in p.parts
            and "__pycache__" not in p.parts
        ]


def check_json(path: Path) -> None:
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{rel(path)}: invalid JSON: {exc}")


def check_python(path: Path) -> None:
    try:
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
    except SyntaxError as exc:
        errors.append(f"{rel(path)}: Python syntax error: {exc}")


def check_yaml(path: Path) -> None:
    try:
        import yaml
    except ImportError:
        warnings.append("PyYAML is not installed; YAML checks skipped")
        return
    try:
        yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{rel(path)}: invalid YAML: {exc}")


def check_manifest(path: Path, required: Iterable[str]) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return  # already reported by check_json
    missing = [key for key in required if key not in data]
    if missing:
        errors.append(f"{rel(path)}: missing keys: {', '.join(missing)}")


def check_secrets(path: Path) -> None:
    if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        warnings.append(f"{rel(path)}: cannot read: {exc}")
        return
    for pattern, label in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(0)
            if label == "private IPv4" and value in ALLOWED_IPV4:
                continue
            line = text.count("\n", 0, match.start()) + 1
            errors.append(f"{rel(path)}:{line}: possible {label}: {value[:40]}")


def check_local_ignored() -> None:
    local = ROOT / "local"
    if not local.exists():
        return
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "local"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if tracked:
            errors.append("local/ is tracked by git; remove it from the index")
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "local"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if ignored.returncode != 0:
            errors.append("local/ is not ignored by .gitignore")
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"cannot check local/ with git: {exc}")


def check_readme_images() -> None:
    readme = ROOT / "README.md"
    if not readme.exists():
        errors.append("README.md is missing")
        return
    for match in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", readme.read_text(encoding="utf-8")):
        target = match.group(1).strip()
        if target.startswith(("http://", "https://", "#")):
            continue
        # Ignore cache-busting suffixes like ?v=... or #anchor.
        path = target.split("#", 1)[0].split("?", 1)[0]
        if not (ROOT / path).is_file():
            errors.append(f"README.md: screenshot not found: {target}")


def main() -> int:
    files = tracked_files()
    if not files:
        errors.append("no tracked files found")

    for path in files:
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix == ".json":
            check_json(path)
        elif suffix == ".py":
            check_python(path)
        elif suffix in {".yaml", ".yml"}:
            check_yaml(path)
        check_secrets(path)

    check_manifest(
        ROOT / "custom_components" / "chunmi_pre_cooker" / "manifest.json",
        ("domain", "name", "version", "codeowners", "documentation", "issue_tracker"),
    )
    check_manifest(
        ROOT / "extra_components" / "mijia_auth" / "manifest.json",
        ("domain", "name", "version", "codeowners", "documentation"),
    )
    check_manifest(
        ROOT / "hacs.json",
        ("name", "render_readme", "homeassistant"),
    )
    check_local_ignored()
    check_readme_images()

    print(f"checked {len(files)} tracked files")
    for warning in warnings:
        print(f"warning: {warning}")
    if errors:
        print("\nFAILED:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("OK: no problems found")
    return 0


if __name__ == "__main__":
    sys.exit(main())

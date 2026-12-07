#!/usr/bin/env python
"""Deploy one Lovelace view from a YAML template into a live (storage) dashboard.

The workspace keeps dashboards as YAML templates; Home Assistant stores its live
dashboards in `/config/.storage/lovelace.<id>`. This script pushes a single view
from a YAML template into an existing dashboard *without* touching the other
views, and backs up the storage file first.

How it works:
  1. reads the current config through the WebSocket API (`lovelace/config`);
  2. replaces the view with the same `path` (or appends it);
  3. validates that every referenced entity exists in HA;
  4. backs up `/config/.storage/lovelace.*` and saves via `lovelace/config/save`.

Usage:
  py -3 scripts/deploy-cooker-dashboard-view.py
  py -3 scripts/deploy-cooker-dashboard-view.py --template lovelace/cooker-dashboard.yaml
  py -3 scripts/deploy-cooker-dashboard-view.py --dry-run
  py -3 scripts/deploy-cooker-dashboard-view.py --dashboard-url-path dashboard-main
  py -3 scripts/deploy-cooker-dashboard-view.py --storage-dir /path/to/config/.storage

Connection settings are read from the HA_URL / HA_TOKEN environment variables,
or from local/private/ha.env (HA_URL, HA_TOKEN). The file is gitignored and its
values are never printed. --storage-dir is optional: without it the script
cannot make a file-level backup of .storage, so the WebSocket config remains
the source of truth.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE = ROOT / "lovelace" / "cooker-dashboard.yaml"
PRIVATE_DIR = ROOT / "local" / "private"
TMP_DIR = ROOT / "local" / "tmp"
HA_ENV: dict[str, str] = {}


def load_env() -> dict[str, str]:
    env = {
        key: os.environ[key]
        for key in ("HA_URL", "HA_TOKEN")
        if os.environ.get(key)
    }
    path = PRIVATE_DIR / "ha.env"
    if (not env.get("HA_URL") or not env.get("HA_TOKEN")) and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                env.setdefault(key.strip(), value.strip())
    if not env.get("HA_URL") or not env.get("HA_TOKEN"):
        raise SystemExit(
            "Set HA_URL and HA_TOKEN environment variables, or create "
            f"{path} with HA_URL=... and HA_TOKEN=..."
        )
    return env


def ws_env() -> dict[str, str]:
    return {
        **os.environ,
        "HA_URL": HA_ENV["HA_URL"],
        "HA_TOKEN": HA_ENV["HA_TOKEN"],
    }


def ws_call(type_name: str, payload: dict[str, Any] | None = None) -> Any:
    """One-shot WebSocket call, returns the parsed result."""
    script = ROOT / "scripts" / "ha_ws.js"
    cmd = ["node", str(script), type_name]
    if payload is not None:
        cmd.append(json.dumps(payload))
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", timeout=120,
        env=ws_env(),
    )
    if proc.returncode != 0:
        raise SystemExit(f"WS {type_name} failed: {proc.stdout}{proc.stderr}")
    return json.loads(proc.stdout)


def ws_save(payload: dict[str, Any]) -> Any:
    script = ROOT / "scripts" / "ha_ws_payload.js"
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = TMP_DIR / "lovelace_save_payload.json"
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run(
        ["node", str(script), "lovelace/config/save", str(tmp)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
        env=ws_env(),
    )
    if proc.returncode != 0:
        raise SystemExit(f"WS lovelace/config/save failed: {proc.stdout}{proc.stderr}")
    return proc.stdout.strip()


def fetch_entity_ids(env: dict[str, str]) -> set[str]:
    url = env["HA_URL"].rstrip("/") + "/api/states"
    req = urllib.request.Request(
        url, headers={"Authorization": "Bearer " + env["HA_TOKEN"]}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
        return {item["entity_id"] for item in json.load(resp)}


def collect_refs(node: Any, found: set[str]) -> set[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("entity", "camera_image", "camera_view", "entity_id") and isinstance(value, str):
                found.add(value)
            elif key == "entities" and isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        found.add(item)
                    else:
                        collect_refs(item, found)
            else:
                collect_refs(value, found)
    elif isinstance(node, list):
        for item in node:
            collect_refs(item, found)
    return found


def backup_storage(storage_dir: Path | None) -> Path | None:
    if storage_dir is None:
        print("backup skipped: pass --storage-dir to copy .storage/lovelace.lovelace")
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backups = []
    if not storage_dir.is_dir():
        print(f"warning: storage dir not reachable: {storage_dir}", file=sys.stderr)
        return None
    for path in storage_dir.glob("lovelace.lovelace"):
        dst = path.with_name(path.name + f".bak-view-{stamp}")
        dst.write_bytes(path.read_bytes())
        backups.append(dst)
    for dst in backups:
        print(f"backup: {dst}")
    return backups[0] if backups else None


def load_config_file(path: Path) -> dict[str, Any]:
    """Read a config from a storage export ({"data": {"config": ...}}) or raw config."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        data = data["data"]
    if isinstance(data, dict) and isinstance(data.get("config"), dict):
        return data["config"]
    return data


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument(
        "--dashboard-url-path",
        default=None,
        help="dashboard url_path; omit for the default dashboard (/lovelace)",
    )
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="save even if entities are missing")
    ap.add_argument(
        "--storage-dir",
        default=None,
        help="path to the HA config/.storage directory for a file-level backup",
    )
    ap.add_argument(
        "--config-from",
        default=None,
        help="read the base config from a storage JSON file instead of the live dashboard",
    )
    args = ap.parse_args()

    global HA_ENV
    HA_ENV = load_env()
    env = HA_ENV
    template = yaml.safe_load(Path(args.template).read_text(encoding="utf-8"))
    view = template["views"][0]
    view_path = view.get("path")
    if not view_path:
        raise SystemExit("template view has no 'path'")

    config = (
        load_config_file(Path(args.config_from))
        if args.config_from
        else ws_call("lovelace/config", {"url_path": args.dashboard_url_path})
    )
    views = config.setdefault("views", [])

    refs = collect_refs(view, set())
    known = fetch_entity_ids(env)
    missing = sorted(refs - known)
    if missing:
        print("missing entities:")
        for item in missing:
            print("  -", item)
        if not args.force:
            raise SystemExit("aborted: fix entity ids or pass --force")

    existing = next((i for i, v in enumerate(views) if v.get("path") == view_path), None)
    if existing is None:
        views.append(view)
        action = "appended"
    else:
        views[existing] = view
        action = "replaced"

    print(
        f"view '{view.get('title')}' (path={view_path}) {action}; "
        f"{len(views)} views total; {len(view.get('cards', []))} cards"
    )
    if args.dry_run:
        print("dry run: nothing saved")
        return

    backup_storage(Path(args.storage_dir) if args.storage_dir else None)
    result = ws_save({"url_path": args.dashboard_url_path, "config": config})
    print("saved:", result.splitlines()[0] if result else "ok")


if __name__ == "__main__":
    main()

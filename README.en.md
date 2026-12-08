# Chunmi Pre Cooker EH1 for Home Assistant

[Русская версия](README.md)

This is a fork of
[`931122/chunmi_pre_cooker_eh1`](https://github.com/931122/chunmi_pre_cooker_eh1)
for the Chinese **Xiaomi Mijia Electric Pressure Cooker 5L**
(`chunmi.pre_cooker.eh1`, YLG01CM).

The fork solves two practical problems:

1. **Starting a cook from Home Assistant.** The stock integration only uses
   local miIO calls, but the firmware rejects local `set_start` with `[4]`.
   This fork retries the same command through the Mijia cloud
   (`api.mijia.tech`, `sid=mijia`) and ships a small `mijia_auth` component for
   QR login and daily silent token refresh.
2. **Showing a human-readable cooking scenario.** The dashboard does not just
   expose buttons: it shows the selected recipe's timing, ingredients, step-by-
   step process, tips, and a link to a similar recipe. The text follows the
   selected cooking mode.

![Dashboard](docs/screenshots/dashboard-standby.png?v=20261208)

## Features

- Cloud fallback for `set_start` / `cancel_cooking`.
- `mijia_auth`: QR login from Home Assistant, daily `passToken` refresh, session
  status, QR served through an authenticated camera entity.
- Auth-file reload + one retry after `MijiaAuthError`; no HA restart needed after
  scanning a new QR.
- Russian integration translation and Lovelace templates.
- Status-based UI lock: while cooking, the settings and start buttons stay on screen but become unavailable, greyed out, and cannot be changed; only Stop remains usable. The same lock is enforced by the integration via `available = false`.
- No custom firmware and no changes to the cooker's safety interlocks.

![Locked while cooking](docs/screenshots/dashboard-locked.png?v=20261208)

## Requirements

- Home Assistant 2024.6+ for the integration. The dashboard template was tested
  on HA 2026.12 (conditional state lists).
- HACS or manual installation.
- Mi Home account, cooker IP, 32-hex token, DID.
- Access to `<config>/.mijia.auth.json` for cloud start.
- `mijia_auth` must be copied manually: HACS installs one integration per repo.

## Quick install

### HACS

1. HACS → Custom repositories → add
   `https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru` as **Integration**.
2. Install **Chunmi Pre Cooker** and restart HA.
3. Add the integration and enter IP / token / DID.

### Mijia Auth

```text
extra_components/mijia_auth  ->  <config>/custom_components/mijia_auth
```

Restart HA, add **Mijia Auth**, then press **Sign in again** and scan the QR in
Mi Home. The auth file is created/updated automatically.

### Dashboard

Copy `lovelace/cooker-card.yaml` and replace `<device>` with your entity prefix,
or deploy the full view:

```powershell
py -3 scripts/deploy-cooker-dashboard-view.py --dry-run
py -3 scripts/deploy-cooker-dashboard-view.py --storage-dir <config>/.storage
```

The connection is read from `HA_URL` / `HA_TOKEN` or `local/private/ha.env`
(gitignored).

## Safety

The cooker controls heat and pressure. This project does **not** bypass the
firmware's lid/lock/sensor interlocks. Test with water, lid closed and locked,
and stay nearby. Never publish `.mijia.auth.json`, tokens, QR codes, or your
Home Assistant credentials.

## Documentation

- [docs/install-human.md](docs/install-human.md) — detailed human install guide.
- [docs/install-agents.md](docs/install-agents.md) — deterministic guide for AI
  agents (OpenCode, Claude Code, Codex, Cursor, etc.).
- [docs/porting-other-cookers.md](docs/porting-other-cookers.md) — adapting the
  project to another pressure cooker and its recipes.
- [docs/device-research.md](docs/device-research.md) — protocol and firmware
  research notes.
- [AGENTS.md](AGENTS.md) and [llms.txt](llms.txt) — repository rules and a
  documentation map for LLMs.

## License

MIT. Upstream copyright is preserved in [LICENSE](LICENSE). Not affiliated with
Xiaomi, Mijia, or Mi Home.

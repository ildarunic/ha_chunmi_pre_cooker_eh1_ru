# AGENTS.md — Chunmi Pre Cooker EH1 (Home Assistant)

## Purpose

This repository is a Home Assistant integration and Lovelace project for the
Xiaomi Mijia Electric Pressure Cooker 5L (`chunmi.pre_cooker.eh1`). The main
feature beyond device control is a human-readable cooking scenario shown in the
dashboard and selected by the cooking mode.

Read first:

- `README.md` — project overview and screenshots.
- `docs/install-human.md` — human installation guide.
- `docs/install-agents.md` — deterministic agent installation protocol.
- `docs/porting-other-cookers.md` — adapting to another cooker.
- `docs/device-research.md` — protocol/firmware notes.
- `llms.txt` — short documentation map for LLMs.

## Safety rules

- The cooker controls heat and pressure. Never bypass lid, lock, pressure, or
  temperature interlocks.
- Do not start cooking unless the user explicitly confirms: water in the pot,
  lid closed and locked, and the user is present.
- Do not change or remove safety-related firmware logic. This project uses stock
  firmware and stock safety checks.
- Treat `cookCode` as model-specific. Do not copy it to another model without
  verification.
- Do not propose custom firmware for the main power MCU. The only realistic
  custom-firmware scope, if any, is the Wi-Fi/UI module, and it is out of scope
  for this repository.

## Secrets and privacy

Never commit or print:

- Home Assistant long-lived tokens, `HA_TOKEN`;
- device `token`, Xiaomi `serviceToken`, `passToken`, `ssecurity`;
- `.mijia.auth.json`, `ha.env`, `secrets.yaml`, `*.token`, `*.log`;
- QR codes used for login;
- real IPs/DIDs in documentation examples (use `<COOKER_IP>`, `<DID>`, etc.).

`local/` is for local working copies, dumps, and secrets. It is gitignored and
must never be added to git. If a secret reaches the working tree, stop and clean
it before any commit or push.

## Repository rules

- Keep the integration installable by HACS: exactly one integration under
  `custom_components/` (`chunmi_pre_cooker`).
- `mijia_auth` stays in `extra_components/` because HACS installs only one
  integration per repository. It is copied manually.
- Do not add CI that requires secrets or a live device. The validation script
  must run offline.
- Keep `lovelace/cooker-dashboard.yaml` usable as an example. Entity prefixes may
  differ between installations; use placeholders in new docs.
- Preserve upstream MIT attribution in `LICENSE` and README.

## Validation

Before claiming success:

```bash
python scripts/validate_repo.py
git status --short
```

`validate_repo.py` checks JSON/YAML/Python syntax and scans tracked files for
obvious secrets and private addresses. A clean `git status` must not contain
`local/`.

For UI changes, test in a live HA if available:

1. `standby`: controls active;
2. `cooking`/`paused`/`delayed`: the lock warning is shown, controls stay
   visible but are `unavailable` (greyed, not clickable), stop is active;
3. `unknown`/`unavailable`: controls `unavailable` with a warning.

Never fake a cooking run on a real device to test UI. Use state injection only if
the user approves it and no command is sent to the cooker.

## Docs style

- Russian is the primary user language; keep `README.md` and `docs/install-human.md`
  in Russian. `README.en.md` is the short English overview.
- Separate confirmed facts from hypotheses.
- Use placeholders for secrets and addresses.
- Link to official Home Assistant/HACS docs instead of duplicating them.

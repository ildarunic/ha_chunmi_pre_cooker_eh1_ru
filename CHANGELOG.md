# Changelog

## 1.0.1 — 2026-12-07

- Add Mijia cloud fallback for `set_start` / `cancel_cooking` through
  `https://api.mijia.tech/app` (`sid=mijia`).
- Reload the auth file and retry once after `MijiaAuthError`.
- Add the standalone `mijia_auth` component: QR login, daily silent
  `serviceToken` refresh, session status sensor, authenticated QR camera.
- Add Russian translation for the integration.
- Add Lovelace templates: compact card, full cooker dashboard, conditional auth
  card.
- Add status-based UI lock: hide recipe/taste/duration and start/keep-warm/saute
  while the cooker is active; keep stop available.
- Add human and agent installation docs, screenshots, porting guide, and
  validation tooling.

## Upstream

Forked from
[`931122/chunmi_pre_cooker_eh1`](https://github.com/931122/chunmi_pre_cooker_eh1)
(MIT).

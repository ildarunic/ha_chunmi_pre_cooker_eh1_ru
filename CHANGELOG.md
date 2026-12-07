# Changelog

## Unreleased

- Add temperature and pressure gauges with colored zones, needles and the
  current zone label in the gauge centre; a `tile` card under each gauge shows
  the numeric value and a 2-hour trend graph (built-in cards, no frontend
  resources).
- Show the remaining time against the mode estimate and the planned pressure
  hold under the corresponding roadmap stage.
- Add a five-stage cook progress card (heat → pressurise → hold → release →
  done) with the current stage highlighted, plus hints and pressure/lock
  warnings. The last stage becomes «Готово, подогрев» while keep-warm is on.
- Make the status lock disable controls instead of hiding them: `select`,
  `number`, start, keep-warm and sauté become `unavailable` while cooking, so
  Home Assistant greys them out in every card; stop stays active.
- Show the recipe text for the dish that is actually cooking, falling back to
  the selected mode when idle.
- Display `remaining_time` in minutes by default; document the
  `total_remaining_seconds` attribute for unit-independent templates.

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

# Security policy

## What must never be published

- Home Assistant long-lived access tokens (`HA_TOKEN`).
- Xiaomi device token (32 hex characters).
- `serviceToken`, `ssecurity`, `passToken`, `cUserId`, `deviceId` from
  `.mijia.auth.json`.
- QR login images and QR payloads.
- Real public/private IPs and DIDs in issues, screenshots, logs, or docs.
- `local/`, `ha.env`, `secrets.yaml`, `*.token`, `*.log`, `.mijia.auth.json`.

Use placeholders in public text: `<COOKER_IP>`, `<TOKEN>`, `<DID>`, `<HA_URL>`,
`<CONFIG_DIR>`.

## Auth file

`<config>/.mijia.auth.json` is a session key for the Xiaomi/Mijia account. It is
read by `chunmi_pre_cooker` (cloud fallback) and managed by `mijia_auth`. The
component writes it atomically and never logs token values.

If the file is exposed:

1. Revoke the session from Mi Home / Xiaomi account security if possible.
2. Stop Home Assistant or remove the file.
3. Press **Sign in again** in `mijia_auth` and scan a fresh QR.
4. Check that the old file is not present in git history, backups, or a public
   issue.

## QR login

The QR is served through the authenticated `camera.mijia_auth_qr_code` entity.
Anyone who scans it first gets the session. Do not put it in a public dashboard,
screenshot, or chat.

## Reporting a vulnerability

Open a private security advisory on GitHub if available, or contact the
maintainer via the repository profile. Do not paste secrets, auth files, or full
logs into a public issue. Redact IPs, DIDs, tokens, and cookies.

## Supported versions

Only the current `main` branch and the latest release are supported. This is a
community fork; Xiaomi/Mijia endpoints are undocumented and can change.

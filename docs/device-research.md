# Device research — chunmi.pre_cooker.eh1

## Summary

`chunmi.pre_cooker.eh1` — китайская Xiaomi Mijia Electric Pressure Cooker 5L / YLG01CM. Публичный MIoT spec даёт минимальный контроль; реальное управление идёт через miIO методы `set_start`/`cancel_cooking` и проприетарные `cookCode` профили. Для Home Assistant уже есть рабочая кастомная интеграция; для русификации дисплея и кастомной прошивки нет простого безопасного пути.

## Confirmed facts

| Area | Fact | Confidence | Source |
|---|---|---|---|
| Model | `chunmi.pre_cooker.eh1`, pressure cooker, CN | High | MIoT spec / issue |
| Hardware | ESP32 mentioned by users | Medium | syssi/xiaomi_cooker#16 |
| Public MIoT | status, left-time, temperature, cancel-cooking, cooking-finished | High | MIoT spec |
| Real miIO methods | `set_start [nameGBK,cookCode]`, `cancel_cooking`, etc. | High | syssi/xiaomi_cooker#16 |
| HA integration | `931122/chunmi_pre_cooker_eh1` exists, local miIO polling | High | GitHub repo code |
| Start limitation | Local UDP write may be rejected `[4]`; integration tries MIPS RPC via Xiaomi Central Hub | High | integration code/readme |
| Russian display | No official/public RU display firmware path found | Medium | research, absence of evidence in provided sources |

## Protocol notes

### miIO transport

- UDP port 54321.
- Hello handshake, device ID/timestamp sync.
- AES-CBC encryption using token-derived key/IV (standard miIO pattern).
- `miIO.info` returns `model`, `hw_ver=esp32`, `fw_ver=2.0.7_0018`, and (like many miIO devices) the device token. Do not log or commit the token.

### Property reads (verified 2026-12-06)

- **One property per `get_prop` call.** `get_prop ["all"]` returns `[]`.
- Passing several properties returns only the first value (and may time out); the issue example `get_prop ['status','phase',...]` → `[1]` is just `status`.
- Unsupported names (`rice`, `t_congee`, `t_love`, `boil`, `code`, `all`) return `[]`.
- `get_step_cookdata`, `get_temp_history`, `get_cook_data` time out locally (issue reports `-9999 user ack timeout`).
- Standby snapshot: `status=10`, `phase=0`, `temp=24`, `kpa=0`, `c_lock=2`, `c_status=1`, `version=18`, `e_code=0`, `en_warm=255`, `c_push=127`.
- `menu` can be UTF-16LE (`0108` + `Warm `) rather than GBK; the current `decode_menu_gbk()` stops at the first `00` and would return only `W`.

### Start cooking

- Method: `set_start`
- Params: `[nameGBK, cookCode]` — **two** parameters (confirmed in issue #16 and component).
- `nameGBK`: recipe name encoded in GBK hex format.
- `cookCode`: large hex heating profile; integration contains CRC16 and duration/taste customization logic.
- `set_menu` takes **three** parameters: `[nameGBK, cookCode, bell]`.
- Local writes are rejected with `[4]` even when the lid is closed and locked (`c_status=2`, `c_lock=1`); this is a firmware restriction on unauthenticated local UDP writes, not the interlock.
- **Confirmed cloud path (2026-12-07):** the legacy `POST https://api.io.mi.com/app/home/rpc/{did}` + `sid=xiaomiio` now returns `{"code":-127,"message":"client withdraw"}` for this account. The current Mi Home gateway is `https://api.mijia.tech/app` with `sid=mijia`; QR login via `mijiaAPI` 5.0.0, then `home/rpc/{did}` accepts miIO methods.
- Successful live test: `set_start ["极速煮饭", cookCode] -> [1]`; after 12 s `status=2` (cooking), `t_left=2100` (35 min), `menu=0103` + GBK `极速煮饭`; `cancel_cooking -> [1]`, `status=1` (standby).
- Cloud success code for `set_start`/`cancel_cooking` is `[1]`, not `["ok"]`.
- `get_prop` on the new gateway accepts a list of properties in one call and returns values in the same order.
- HA integration fallback: `custom_components/chunmi_pre_cooker/cloud.py` implements the RC4-signed `api.mijia.tech` client; `device.py` calls it when local/MIPS writes fail. Auth file `/config/.mijia.auth.json` is a secret. This fork includes the fallback, so no post-HACS patch is required.
- HA end-to-end test (2026-12-07): Start button returned HTTP 200, device went to `status=cooking`, `phase=preheating`, `t_left=2100`; Stop returned to `standby`. Log line: `米家云 home/rpc set_start 结果: [1]`. The auth file is loaded via `hass.async_add_executor_job` to avoid a blocking-call warning.
- The auth file expires after ~30 days. A separate `mijia_auth` custom component now manages the lifecycle automatically.
- **`mijia_auth` (2026-12-07):** independent custom component, not overwritten by HACS updates of `chunmi_pre_cooker`. It reads `expireTime`, silently refreshes `serviceToken` through `passToken` once a day, creates a persistent notification when the session is `expiring`/`expired`, and exposes a QR login flow (`sid=mijia`, `account.xiaomi.com`). The QR PNG is kept in memory and served through the authenticated `camera.mijia_auth_qr_code` proxy, never through public `/local`.
- Entities: `sensor.mijia_auth_auth_status`, `button.mijia_auth_sign_in_again`, `button.mijia_auth_refresh_token`, `camera.mijia_auth_qr_code`.
- QR test without scanning: removing the auth file produced `expired`; pressing the button produced `qr_ready` and a 5282-byte PNG; restoring the auth file returned the state to `ok`.
- Silent refresh test: `button.mijia_auth_refresh_token` extended `expireTime`, and a subsequent `home/rpc get_prop` with the refreshed token returned `[1,1,2,0,30,0]`.
- On auth errors, `chunmi_pre_cooker/cloud.py` raises `MijiaAuthError`; `device.py` reloads the auth file and retries once, so a freshly scanned token is picked up without restarting HA.
- Dashboard template: `lovelace/mijia-auth-card.yaml` (conditional card shown when `sensor.mijia_auth_auth_status != 'ok'`), also inserted into `cooker-dashboard.yaml`.
- If `passToken` is revoked, the QR button is the primary recovery path. Manual probe scripts are not part of the public repository.

### Useful properties seen in integration

`status, phase, menu, t_cook, t_left, t_pre, t_kw, taste, temp, kpa, favs, akw, c_lock, c_status, c_enable, c_phase, s_cook1, s_cook2, s_cook3, version, t_start, t_finish, t_ccook, e_code, t_pre1..t_pre8, en_warm, e_press, setting, c_push`.

### Safety signals

- `c_status` — lid closed/seated indicator in integration logic.
- `c_lock` — handle lock indicator in integration logic.
- Integration warns/refuses unsafe start conditions.

## HA integration architecture (`931122/chunmi_pre_cooker_eh1`)

- `manifest.json`: domain `chunmi_pre_cooker`, `local_polling`, config flow, dependency `cryptography`.
- `device.py`: miIO handshake/encrypt/decrypt/get_prop/start/cancel; MIPS RPC fallback via `xiaomi_home` internals.
- `coordinator.py`: polling, dynamic interval, mode/taste/duration selection, cookCode customization.
- `select.py`: cooking mode and taste.
- `number.py`: holding duration.
- `button.py`: start, cancel, open-lid juice, keep warm.
- `sensor.py`: status, phase, remaining time, temperature, pressure, current menu, lid, lock.
- `translations/`: en, zh-Hans only.

## Firmware / display / custom firmware

### Can display be switched to Russian on stock firmware?

Not with any confirmed official method found during this research. Treat as **unsupported/unknown** until proven by vendor docs or verified dump.

### Is custom ESP32 firmware possible?

Possible, but split it into two very different projects:

1. **Replace only the Wi-Fi/UI module** (ESP32 on the display board) with ESPHome, keeping the stock power MCU and all safety interlocks. This is the realistic and relatively safe path.
2. **Replace the main power MCU** that controls the heater/pressure. Not recommended: safety-critical, no schematic/protocol, high risk.

What is known about the hardware (2026-12-06):

- Display/key board: `CMRHYMJC01`; module looks like **ESP32-WROOM-32D** (shielded, antenna, 14+14+10 pads), plus buzzer, battery, **J8 (4-pin)** and **J6 (2-pin)** — the only connectors wired to the board. Unpopulated J2 (4-pin) and an **unpopulated 7-pin ESP32 programming/debug header** (`IO0 / GND / RX / TX / 3V3 / GND / EN`; silkscreen partly `IO / ? / RX / TX / VCC / GND`). The 7-pin header is **not** the power-board link.
- The functional inter-board link goes through **J8/J6**. Hypothesis: J8 (4-pin) is power + UART or I²C (`VCC/GND/TX/RX` or `VCC/GND/SDA/SCL`); J6 (2-pin) is a separate sensor (lid NTC or reed/lock switch). Verify by continuity, voltage levels and a logic capture.
- Power board: `RDRHMYL5LP01` / `CM-YLB-MY3-POW-P14`; `IHFB01.02` also seen.
- Sensors: `CPS-3150` is a **magnetic proximity switch / reed sensor** (likely lid/lock interlock), **not** a pressure sensor; lid NTC **100 kΩ, R3950**. The pressure sensor type is not confirmed yet.
- `miIO.info`: `hw_ver=esp32`, `fw_ver=2.0.7_0018`.

Architecture hypothesis: ESP32 is the network/UI bridge; a separate MCU controls heating, relays, sensors and safety. Supporting evidence:

- `mathismueller/esphome-xiaomi-rice-cooker` (IHFB01CM, same `IHFB01` family): ESP8285 + NXP LPC1100 over UART 115200; ESPHome replaces only the ESP, the power MCU stays stock.
- `VlasovLabTech/mcl02m-custom-firmware` (MCL02M): ESP32-WROOM-32D + power board over I²C; only the ESP32 application is replaced; the power MCU keeps heating and hardware protection.

Required before any serious attempt:

1. Boot-log over UART (3.3 V, device unplugged from mains) to identify the module, flash size and main MCU.
2. `espefuse.py summary` — check secure boot / flash encryption.
3. Full flash dump, read twice and compare SHA-256; never write before a verified backup.
4. Confirm the protocol between ESP32 and the main MCU (UART vs I²C) and whether the stock `set_start` profile can be spoken.
5. Safety review: pressure/temperature sensing, lid/lock interlocks, heater/valve control, fail-safe defaults.
6. Use a spare board for experiments, not the only cooker.

Risks:

- Bricking device.
- Unsafe heating/pressure behavior.
- Loss of safety interlocks.
- Legal/warranty issues.

## Recommended path

1. Use stock firmware.
2. Integrate with `931122/chunmi_pre_cooker_eh1`.
3. Localize HA UI/card to Russian.
4. Start without a gateway is **confirmed working** through the modern Xiaomi/Mijia cloud: `https://api.mijia.tech/app` + `sid=mijia`, method `home/rpc/{did}` with `set_start`/`cancel_cooking`. The legacy `api.io.mi.com` + `sid=xiaomiio` path now returns `-127 client withdraw`. No hub/gateway is needed.
5. Do not use `biGdada/hass-rice-cooker` as a solution for `chunmi.pre_cooker.eh1`: it polls `get_prop ["all"]` (empty here), its pressure profiles are 228 chars (ours are 358), and it sends `set_start` with one parameter instead of two.
6. Only consider firmware RE if there is a clear hardware-research goal and proper safety controls; prefer replacing only the Wi-Fi/UI module, never the main power MCU.

## Research links

- `syssi/xiaomi_cooker` issue #16 (methods + properties): https://github.com/syssi/xiaomi_cooker/issues/16
- Rejected local integration (`get_prop ["all"]` based): https://github.com/biGdada/hass-rice-cooker
- ESPHome replacement for Xiaomi rice cooker IHFB01CM (ESP8285 + LPC1100, UART protocol): https://github.com/mathismueller/esphome-xiaomi-rice-cooker
- Custom firmware for Xiaomi MCL02M (ESP32-WROOM-32D + power board over I²C): https://github.com/VlasovLabTech/mcl02m-custom-firmware
- Teardown article for MCL02M: https://vlasovlab.ru/en/articles/xiaomi-mijia-mcl02m-custom-firmware/
- YLG01CM display/key board `CMRHYMJC01` photos: https://www.fruugo.co.uk/for-xiaomi-mijia-pressure-pot-ylg01cm-display-board-key-board-computer-board-cmrhymjc01/p-278844654-620199439
- YLG01CM teardown video: https://www.bilibili.com/video/BV12QwdeYEYe/
- Lid NTC replacement (100 kΩ, R3950): https://www.mydigit.cn/thread-415965-1-1.html
- Lid disassembly/cleaning: https://www.mydigit.cn/thread-479218-1-1.html
- Teardown summary (1000 W, lid-open cutoff): https://post.smzdm.com/p/aggmm4dw/
- Part numbers seen in listings: `CMRHYMJC01` (display/key/computer), `IHFB01.02`, `RDRHMYL5LP01` / `CM-YLB-MY3-POW-P14` (power board), `CPS-3150` (magnetic proximity/reed sensor, likely lid/lock; not pressure).
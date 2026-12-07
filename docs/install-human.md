# Установка для людей

Пошаговая инструкция для Home Assistant. Если вы ставите проект через агента
(OpenCode, Claude Code, Codex, Cursor), используйте
[install-agents.md](install-agents.md): там тот же процесс описан как протокол
с проверками.

## 0. Безопасность

Скороварка управляет нагревом и давлением. Не запускайте приготовление без
воды, с открытой крышкой или без человека рядом. Проект не обходит
предохранители прошивки: он только передаёт штатные команды.

Не публикуйте и не пересылайте:

- `token` устройства;
- `DID`, если не хотите публиковать идентификатор;
- `/config/.mijia.auth.json` (`serviceToken`, `ssecurity`, `passToken`);
- QR-код входа;
- long-lived token Home Assistant.

## 1. Что понадобится

| Параметр | Где взять |
| --- | --- |
| `<COOKER_IP>` | IP скороварки в вашей LAN |
| `<TOKEN>` | 32 hex-символа, Mi Home / Xiaomi Cloud Tokens Extractor |
| `<DID>` | ID устройства в Mi Home; можно оставить пустым, интеграция читает из handshake |
| `<HA_URL>` | например `http://homeassistant.local:8123` |
| `<HA_TOKEN>` | long-lived token Home Assistant |
| `<CONFIG_DIR>` | каталог конфигурации HA, обычно `/config` |

Проверить token до установки:

```powershell
py -3 tools/miio_probe.py --host <COOKER_IP> --token <TOKEN>
```

Ожидаемо: `HELLO ok ... DID=...`, затем `get_prop(status) -> ...` и список
свойств. Если token неверный, будет ошибка расшифровки — не добавляйте
устройство, пока проверка не прошла.

## 2. Установка интеграции

### Вариант A: HACS

1. HACS → меню «⋮» → **Custom repositories**.
2. Repository: `https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru`.
3. Category: **Integration**.
4. Установите **Chunmi Pre Cooker**.
5. Перезапустите Home Assistant.

Для **HACS default store / Marketplace** репозиторий подготовлен, но
включение требует отдельного PR в `hacs/default` после публикации. Пока
используйте custom repository.

### Вариант B: вручную

Скопируйте каталог:

```text
custom_components/chunmi_pre_cooker
  -> <CONFIG_DIR>/custom_components/chunmi_pre_cooker
```

Перезапустите Home Assistant.

### Добавление устройства

**Настройки → Устройства и службы → Добавить интеграцию → Chunmi**.
Введите IP, token и DID. Если DID пустой, интеграция возьмёт его из handshake.

После добавления проверьте, что обновляются:

- `sensor.<device>_status`
- `sensor.<device>_cooking_phase`
- `sensor.<device>_remaining_time`
- `sensor.<device>_cooker_temperature`
- `sensor.<device>_current_pressure`
- `sensor.<device>_lid_status`
- `sensor.<device>_lid_lock_status`

Префикс `<device>` зависит от имени устройства и языка интерфейса. Точные
`entity_id` смотрите в **Настройки → Устройства и службы → устройство →
Сущности**.

## 3. Установка `mijia_auth`

`mijia_auth` — отдельный компонент. HACS устанавливает из одного репозитория
только одну интеграцию, поэтому он лежит в `extra_components/` и ставится
вручную.

```text
extra_components/mijia_auth
  -> <CONFIG_DIR>/custom_components/mijia_auth
```

Перезапустите HA, затем **Настройки → Устройства и службы → Добавить
интеграцию → Mijia Auth**.

Параметры:

| Параметр | По умолчанию | Назначение |
| --- | --- | --- |
| Auth file path | `/config/.mijia.auth.json` | Файл сессии Xiaomi |
| Locale | `en_GB` | Значение для сервиса аккаунта; для RU/CN работает `en_GB` |
| Dashboard path | `/lovelace` | Ссылка в уведомлениях; можно поменять через **Настроить** |

### Первый вход

1. Откройте интеграцию **Mijia Auth**.
2. Нажмите **«Войти заново»** (`button.mijia_auth_sign_in_again`).
3. Статус станет `qr_ready`, в `camera.mijia_auth_qr_code` появится QR.
4. Откройте Mi Home на телефоне с тем же аккаунтом Xiaomi и отсканируйте QR.
5. Дождитесь статуса `ok`; файл `<CONFIG_DIR>/.mijia.auth.json` создастся
   автоматически.

QR действует около двух минут. Если не успели — нажмите кнопку ещё раз.

### Если auth-файл уже есть

Скопируйте его в `<CONFIG_DIR>/.mijia.auth.json` и перезапустите HA (или
перезагрузите запись `mijia_auth`). Проверьте, что статус `ok` и
`days_left > 0`.

## 4. Установка дашборда

### Компактная карточка

1. Откройте `lovelace/cooker-card.yaml`.
2. Замените `<device>` на свой префикс `entity_id`.
3. Добавьте карточку вручную в нужный дашборд.

### Полный вид «Скороварка»

В `lovelace/cooker-dashboard.yaml` используется пример с префиксом
`kukhnia_risovarka_agava_`. Замените его на свой префикс по всему файлу.

Залить вид в живой storage-дашборд, не трогая остальные:

```powershell
cd <путь к репозиторию>
$env:HA_URL = "<HA_URL>"
$env:HA_TOKEN = "<HA_TOKEN>"
py -3 scripts/deploy-cooker-dashboard-view.py --dry-run
py -3 scripts/deploy-cooker-dashboard-view.py --storage-dir <CONFIG_DIR>/.storage
```

Без `--storage-dir` скрипт не сможет сделать файловый бэкап, но сохранит через
WebSocket API. `--dry-run` проверяет, что все `entity_id` существуют.

Если HA работает на другом компьютере и `<CONFIG_DIR>` недоступен локально,
пропустите `--storage-dir`; перед этим сделайте бэкап `.storage` вручную.

## 5. Проверка работы

1. **Чтение.** Статус, температура, давление, крышка и замок меняются при
   работе устройства.
2. **Ожидание.** В статусе `standby` на дашборде видна карточка «Управление».
3. **Блокировка.** Запустите короткий режим с водой. Во время `cooking`
   появляется «🔒 Настройки заблокированы», карточка «Управление» остаётся на
   месте, но её элементы становятся серыми и недоступными, а «Остановить»
   продолжает работать.
4. **Стоп.** Нажмите «Остановить»; устройство возвращается в `standby`.
5. **Авторизация.** Нажмите «Обновить токен» в `mijia_auth`; статус должен
   остаться `ok`, срок — продлиться.

Первый запуск делайте только с водой, крышка закрыта и заперта, вы рядом.

## 6. Обновления

- **Основная интеграция** обновляется через HACS. Ваши правки в
  `custom_components/chunmi_pre_cooker` могут быть перезаписаны — это нормально
  для HACS.
- **`mijia_auth`** HACS не обновляет: после обновления репозитория скопируйте
  `extra_components/mijia_auth` в `<CONFIG_DIR>/custom_components/mijia_auth`
  заново и перезапустите HA.
- **Дашборд** — это шаблон, а не HACS-компонент. Обновляйте его вручную.

## 7. Если что-то не работает

| Симптом | Что проверить |
| --- | --- |
| `set_start` возвращает `[4]` | Локальная запись отклонена прошивкой. Нужен `mijia_auth` и auth-файл; проверьте лог `MijiaAuthError` |
| `MijiaAuthError` / `auth error` | Сессия истекла или `passToken` отозван: нажмите «Войти заново» и отсканируйте QR |
| QR не появляется | Статус `qr_pending`/`error`; нажмите кнопку ещё раз, проверьте доступ к `account.xiaomi.com` |
| Устройство не найдено | IP, UDP 54321, одна ли сеть, не блокирует ли firewall |
| Нет сущностей | Перезапустите HA, проверьте `custom_components/chunmi_pre_cooker` и лог интеграции |
| Дашборд пустой | Не заменён префикс `entity_id`; запустите `--dry-run` |
| Настройки не блокируются | Проверьте `sensor.<device>_status` и версию frontend (нужны conditional state lists) |

## 8. Где смотреть дальше

- [../README.md](../README.md) — обзор проекта.
- [install-agents.md](install-agents.md) — установка агентом.
- [porting-other-cookers.md](porting-other-cookers.md) — другая скороварка.
- [device-research.md](device-research.md) — протокол и исследование.

# Установка агентом

Инструкция для AI-агентов в OpenCode, Claude Code, Codex, Cursor, Continue и
других инструментах, которые умеют читать репозиторий и выполнять команды.
Цель — поставить интеграцию, `mijia_auth` и дашборд, не утащив секреты в git и
не обойдя предохранители скороварки.

## 1. Прочитайте это перед действиями

1. `README.md` — что это за проект.
2. `AGENTS.md` — жёсткие правила репозитория.
3. `llms.txt` — карта документации.
4. `docs/install-human.md` — человеческая версия шагов.
5. `docs/porting-other-cookers.md` — если устройство не `chunmi.pre_cooker.eh1`.

Если чего-то не хватает (URL, token, путь к config), **спросите пользователя**.
Не угадывайте IP, DID, token, `entity_id` или путь к Home Assistant.

## 2. Жёсткие запреты

- Не печатать в чат и не записывать в файлы репозитория:
  `HA_TOKEN`, `token` устройства, `DID` (если пользователь просит не
  публиковать), `serviceToken`, `ssecurity`, `passToken`, QR-код, содержимое
  `.mijia.auth.json`.
- Не коммитить `local/`, `ha.env`, `secrets.yaml`, `*.token`, `*.log`,
  `.mijia.auth.json`.
- Не добавлять remote, не пушить и не публиковать репозиторий без явной
  команды пользователя.
- Не запускать приготовление, пока пользователь не подтвердит, что он рядом,
  в чаше вода, крышка закрыта и заперта.
- Не менять `ALWAYS_OFF`/реле/предохранители и не предлагать кастомную
  прошивку силового MCU.
- Не «обходить» ошибку `[4]` прямыми облачными командами в обход интеграции:
  используйте штатный fallback.

## 3. Что нужно получить от пользователя

Заполните плейсхолдеры:

| Плейсхолдер | Пример | Секрет? |
| --- | --- | --- |
| `<REPO_DIR>` | путь к этому репозиторию | нет |
| `<CONFIG_DIR>` | `/config` или `C:\...\config` | нет |
| `<HA_URL>` | `http://homeassistant.local:8123` | нет |
| `<HA_TOKEN>` | long-lived token | **да** |
| `<COOKER_IP>` | `192.0.2.10` | нет |
| `<TOKEN>` | 32 hex | **да** |
| `<DID>` | число | maybe |
| `<DEVICE_PREFIX>` | `kukhnia_risovarka_agava` | нет |

Для проверки token можно использовать `tools/miio_probe.py`, но не выводите
сам token в лог.

## 4. Проверка репозитория

```bash
cd <REPO_DIR>
python scripts/validate_repo.py
git status --short
```

Ожидаемо: `validate_repo.py` завершается с кодом 0; в `git status` нет
`local/`, `ha.env`, `.mijia.auth.json` и других секретов.

Если `local/` появился в `git status` — остановитесь и проверьте
`.gitignore`.

## 5. Установка компонентов

### 5.1. Основная интеграция

Если пользователь выбрал HACS, попросите его добавить custom repository
`https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru` и установить
**Chunmi Pre Cooker** через UI. Агент может проверить результат через API.

Если HACS недоступен, скопируйте вручную:

```bash
cp -R custom_components/chunmi_pre_cooker <CONFIG_DIR>/custom_components/
```

Windows PowerShell:

```powershell
Copy-Item -Recurse -Force .\custom_components\chunmi_pre_cooker <CONFIG_DIR>\custom_components\
```

### 5.2. `mijia_auth`

HACS не устанавливает второй компонент из этого репозитория. Скопируйте
вручную:

```bash
cp -R extra_components/mijia_auth <CONFIG_DIR>/custom_components/
```

```powershell
Copy-Item -Recurse -Force .\extra_components\mijia_auth <CONFIG_DIR>\custom_components\
```

### 5.3. Перезапуск

Перезапустите HA:

```bash
curl -s -X POST -H "Authorization: Bearer $HA_TOKEN" \
  -H "Content-Type: application/json" \
  "$HA_URL/api/services/homeassistant/restart"
```

Подождите, пока `/api/` вернёт 200. Не запускайте следующие шаги, пока HA не
поднялся.

## 6. Добавление интеграций

Через UI пользователя:

1. **Настройки → Устройства и службы → Добавить интеграцию → Chunmi**.
2. Ввести `<COOKER_IP>`, `<TOKEN>`, `<DID>`.
3. **Добавить интеграцию → Mijia Auth**.
4. Проверить `sensor.mijia_auth_auth_status`.

Если `mijia_auth` показывает `expired`/`qr_ready`, пользователь должен
отсканировать QR в Mi Home. Агент не должен пытаться автоматически
сканировать QR или логиниться в аккаунт Xiaomi.

## 7. Проверки через API

Токен передавайте только через переменную окружения, не в командной строке,
которая попадёт в историю/лог.

```bash
export HA_URL="<HA_URL>"
export HA_TOKEN="<HA_TOKEN>"

curl -s -H "Authorization: Bearer $HA_TOKEN" "$HA_URL/api/states/sensor.mijia_auth_auth_status"
```

Ожидаемо: `state` = `ok` (или `expiring`, если пользователь ещё не обновил
токен), `days_left` > 0.

Проверка основной интеграции:

```bash
curl -s -H "Authorization: Bearer $HA_TOKEN" "$HA_URL/api/states/sensor.<DEVICE_PREFIX>_status"
```

Ожидаемо: `standby`, `cooking`, `keep_warm`, `completed` и т.п. Если сущности
нет — проверьте лог и `custom_components/chunmi_pre_cooker`.

## 8. Дашборд

1. Замените `<device>` / `kukhnia_risovarka_agava_` в шаблоне на
   `<DEVICE_PREFIX>`.
2. Выполните:

```bash
python scripts/deploy-cooker-dashboard-view.py --dry-run
```

3. Если все `entity_id` найдены:

```bash
python scripts/deploy-cooker-dashboard-view.py --storage-dir <CONFIG_DIR>/.storage
```

`--dry-run` ничего не сохраняет. Без `--storage-dir` бэкап `.storage` не
делается; в этом случае попросите пользователя сделать бэкап вручную.

## 9. Финальная проверка

- [ ] `scripts/validate_repo.py` — exit 0.
- [ ] `sensor.mijia_auth_auth_status` = `ok` или `expiring`.
- [ ] Основные сенсоры скороварки обновляются.
- [ ] В `standby` на дашборде есть «Управление».
- [ ] При `cooking` есть «🔒 Настройки заблокированы», элементы управления
      серые/`unavailable`, «Остановить» доступна.
- [ ] В репозитории нет секретов: `git status --short` чистый или содержит
      только ожидаемые файлы.
- [ ] Пользователь подтвердил, что первый запуск будет с водой и под
      присмотром.

## 10. Промпт для агента

Скопируйте в OpenCode / Claude Code / Codex:

```text
Ты устанавливаешь проект ha_chunmi_pre_cooker_eh1_ru в Home Assistant.

Прочитай README.md, AGENTS.md, llms.txt, docs/install-agents.md и
docs/install-human.md. Действуй строго по docs/install-agents.md.

Сначала спроси у меня:
- путь к репозиторию;
- CONFIG_DIR;
- HA_URL и HA_TOKEN (не печатай их);
- COOKER_IP, TOKEN, DID (не печатай TOKEN);
- префикс entity_id.

Не записывай секреты в файлы, не коммить local/, не пушь в GitHub.
Не запускай приготовление без моего подтверждения: я должен быть рядом,
в чаше вода, крышка закрыта и заперта.

После установки покажи:
1) результат scripts/validate_repo.py;
2) статус sensor.mijia_auth_auth_status;
3) список основных сенсоров;
4) что дашборд показывает в standby и что происходит при cooking.
```

## 11. Если агент ошибся

- Остановитесь, не пытайтесь «дочинить» догадками.
- Проверьте `git status` и `git diff`: не попали ли секреты.
- Если секрет попал в рабочее дерево — удалите файл и очистите историю до
  публикации (или пересоздайте репозиторий).
- Если HA не поднимается — верните предыдущую версию компонента из бэкапа
  `.storage`/`custom_components` и перезапустите.

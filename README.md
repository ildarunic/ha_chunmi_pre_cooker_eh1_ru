# Chunmi Pre Cooker EH1

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.6%2B-18BCEE.svg)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ildarunic&repository=ha_chunmi_pre_cooker_eh1_ru&category=integration)

Интеграция Home Assistant для китайской мультиварки-скороварки **Xiaomi Mijia
Electric Pressure Cooker 5L** (`chunmi.pre_cooker.eh1`, YLG01CM).

Запускает приготовление из HA через облако Mijia, добавляет QR-авторизацию и
показывает **текстовый сценарий готовки** для выбранного режима.

[English overview](README.en.md)

![Дашборд «Скороварка»](docs/screenshots/dashboard-standby.png)

> **Главная фишка — живой текстовый сценарий приготовления.**
> Дашборд показывает не только кнопки, но и пошаговое описание блюда: время,
> ингредиенты, порядок действий, совет и ссылку на похожий рецепт. Текст
> меняется вместе с выбранным режимом.

## Возможности

- **Текстовый сценарий готовки** для каждого режима: прогрев → давление →
  завершение, ингредиенты, шаги, советы.
- **Запуск и остановка из Home Assistant.** Локальный `set_start` прошивка
  отклоняет кодом `[4]`, поэтому интеграция автоматически повторяет вызов через
  облако Mijia (`api.mijia.tech`, `sid=mijia`).
- **QR-авторизация `mijia_auth`**: вход из интерфейса HA, ежедневное тихое
  продление `serviceToken`, статус сессии, QR через защищённый `camera`-proxy.
- **Без перезапуска после QR.** При `MijiaAuthError` интеграция перечитывает
  auth-файл и повторяет запрос один раз.
- **Дорожная карта приготовления** как в Mi Home: «Разогрев → Набор давления
  → Под давлением → Сброс давления → Готово». Текущий этап подсвечен,
  пройденные отмечены зелёным, будущие — серые. Когда включён подогрев,
  последний этап называется «Готово, подогрев».
- **Две шкалы** температуры и давления: цветовые зоны, стрелка и подпись
  текущей зоны в центре («Не подходи!», «Смертельно» и т. п.), а под шкалой —
  число и мини-график за 2 часа.
- **Защита от дурака.** Во время активного цикла настройки и кнопки запуска
  остаются на месте, но становятся серыми и недоступными — менять их нельзя,
  остаётся только «Остановить».
- **Русский интерфейс**: перевод интеграции и шаблоны Lovelace.
- **Без кастомной прошивки**: штатные предохранители и логика устройства не
  меняются.

## Скриншоты

### Текстовый сценарий

![Карточка текстового сценария](docs/screenshots/recipe-card.png)

### Блокировка во время приготовления

![Блокировка настроек](docs/screenshots/dashboard-locked.png)

## Требования

| Компонент | Требование |
| --- | --- |
| Home Assistant | 2024.6+ для интеграции; шаблон дашборда проверен на 2026.12 |
| HACS | Для установки интеграции (или ручная установка) |
| Устройство | `chunmi.pre_cooker.eh1`, IP в одной сети с HA |
| Доступ | `token` (32 hex), `DID` |
| Аккаунт | Mi Home для QR-входа |
| Файлы | `<config>/.mijia.auth.json` для облачного запуска |

## Установка

### HACS (рекомендуется)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ildarunic&repository=ha_chunmi_pre_cooker_eh1_ru&category=integration)

1. HACS → меню «⋮» → **Custom repositories**.
2. Добавьте `https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru`,
   категория **Integration**.
3. Установите **Chunmi Pre Cooker**.
4. Перезапустите Home Assistant.

> Custom repository работает сразу после публикации. Для **HACS default store /
> Marketplace** репозиторий подготовлен (`hacs.json`, manifest, offline
> validation), но включение требует отдельного PR в
> [`hacs/default`](https://github.com/hacs/default).

### Вручную

```text
custom_components/chunmi_pre_cooker
  ->  <config>/custom_components/chunmi_pre_cooker
```

Перезапустите Home Assistant.

### Mijia Auth

`mijia_auth` ставится отдельно: HACS устанавливает из одного репозитория только
одну интеграцию.

```text
extra_components/mijia_auth
  ->  <config>/custom_components/mijia_auth
```

Перезапустите HA и добавьте интеграцию **Mijia Auth**.

### Дашборд

В `lovelace/` лежат:

- `cooker-card.yaml` — компактная карточка, замените `<device>` на свой префикс;
- `cooker-dashboard.yaml` — полный вид «Скороварка» (в примере префикс
  `kukhnia_risovarka_agava_`);
- `mijia-auth-card.yaml` — отдельная условная карточка QR-авторизации.

Полный вид можно залить скриптом:

```powershell
py -3 scripts/deploy-cooker-dashboard-view.py --dry-run
py -3 scripts/deploy-cooker-dashboard-view.py --storage-dir <config>/.storage
```

Скрипт читает `HA_URL`/`HA_TOKEN` из переменных окружения или из
`local/private/ha.env`, проверяет все `entity_id` и сохраняет только один вид.

## Настройка

1. **Настройки → Устройства и службы → Добавить интеграцию → Chunmi.**
2. Введите IP, token и DID. DID можно оставить пустым — он читается из
   handshake.
3. Добавьте **Mijia Auth** и нажмите **«Войти заново»**.
4. Отсканируйте QR в Mi Home; статус станет `ok`.
5. Установите дашборд и замените префикс `entity_id`.
6. Проверьте чтение статуса, крышки и замка.

Подробно: [docs/install-human.md](docs/install-human.md).

## Сущности

| Платформа | Сущности |
| --- | --- |
| `sensor` | `status`, `cooking_phase`, `remaining_time`, `cooker_temperature`, `current_pressure`, `current_recipe`, `lid_status`, `lid_lock_status` |
| `select` | `cooking_mode`, `taste_preference` |
| `number` | `holding_duration` |
| `button` | `start_cooking`, `stop_cooking`, `keep_warm`, `open_lid_saute` |
| `mijia_auth` | `sensor.mijia_auth_auth_status`, `button.mijia_auth_sign_in_again`, `button.mijia_auth_refresh_token`, `camera.mijia_auth_qr_code` |

Точный префикс `<device>` зависит от имени устройства и языка интерфейса.

`remaining_time` по умолчанию показывается в минутах
(`suggested_unit_of_measurement = min`), но внутри хранит секунды и отдаёт
`total_remaining_seconds` в атрибутах. В Jinja и автоматизациях надёжнее
брать атрибут, а не `states()`, чтобы переключение единиц в интерфейсе не
меняло логику.

Кнопки запуска, `select` и `number` во время готовки становятся
`unavailable` — это штатное поведение блокировки, а не потеря связи.

## Сервисы

| Сервис | Назначение |
| --- | --- |
| `chunmi_pre_cooker.start_cooking` | Запуск с параметрами `mode`, `taste`, `duration`, `cook_code`, `name` |
| `chunmi_pre_cooker.cancel_cooking` | Остановка текущей программы или подогрева |

## Текстовые сценарии готовки

Для выбранного режима дашборд показывает:

- тип блюда и примерное время;
- ингредиенты;
- пошаговый процесс;
- совет;
- ссылку на похожий рецепт.

Текст выбирается по фактически готовящемуся блюду
(`sensor.<device>_current_recipe`), а вне готовки — по
`select.<device>_cooking_mode`. Сам текст живёт в
`lovelace/cooker-dashboard.yaml` (Jinja-блок по slug режима). База рецептов —
в `custom_components/chunmi_pre_cooker/recipes.py` и `recipe_details.py`.
Формулировки можно править без изменения Python-логики устройства.

## Ход приготовления

Карточка «Ход приготовления» показывает пять этапов и точку, где скороварка
сейчас:

| Этап | Фазы устройства |
| --- | --- |
| Разогрев | `preheating` |
| Набор давления | `pressurizing` |
| Под давлением | `holding_pressure`, `adding_ingredients`, `waiting_continue` |
| Сброс давления | `depressurizing` |
| Готово | `pressure_relief_open`, `waiting_open`, `completed`, `keep_warm` |

Под треком выводится подсказка: что будет дальше, сколько осталось и
предупреждения (например, «в камере ещё 50 кПа — открывать рано» или
«замок ручки не заблокирован»).

В заголовке видно, сколько осталось и какая оценка была у режима
(`~18 из ~45 мин`), а под этапом «Под давлением» — плановая выдержка
(`план ~30 мин`). Точного расписания по этапам устройство не отдаёт:
длительность разогрева и сброса зависит от воды, загрузки и давления, поэтому
эти этапы не оцениваются.

Карточка не требует `card-mod` или других frontend-ресурсов: это обычный
`markdown` с Jinja. Время берётся из атрибута `total_remaining_seconds`,
поэтому переключение единиц сенсора (`s` ↔ `min`) не ломает расчёт.

## Шкалы

![Шкалы температуры и давления](docs/screenshots/gauges.png)

Две штатные `gauge`-карточки: цветовые зоны, стрелка и подпись текущей зоны в
центре — «Дубак прям!», «Нормально», «Опасно», «Горячо», «Не подходи!»,
«Смертельно» для температуры и «Вакуум», «Нет давления», «Набор», «Рабочее»,
«Высокое», «Предел» для давления. Под каждой шкалой — `tile`-карточка с числом
и мини-графиком за 2 часа (`trend-graph`).

Встроенная gauge-карточка показывает **либо** число, **либо** `label` сегмента —
одновременно она не умеет, а `name` принимает только имя сущности (в шаблоне —
`name: [type: entity]`). Поэтому подпись зоны живёт в центре шкалы, а число и
график — в `tile` под ней. Это поведение frontend, а не ошибка конфигурации.

## Защита от дурака

| Статус | Поведение |
| --- | --- |
| `standby`, `completed`, `keep_warm` | Режим, вкус/текстура, время, старт, подогрев и жарка доступны |
| `cooking`, `paused`, `delayed` | Появляется карточка «🔒 Настройки заблокированы»; настройки и кнопки запуска остаются на экране, но помечены `unavailable`, показаны серыми и не нажимаются; «Остановить» доступна |
| `unknown`, `unavailable` | Элементы управления недоступны, показано предупреждение о недоступности |

Блокировка сделана на уровне интеграции: пока идёт программа, сущности
`select`, `number` и кнопки запуска отдают `available = false`. Home Assistant
сам рисует их серыми и блокирует ввод в любой карточке, а не только в
шаблоне дашборда.

Ограничение действует на интерфейс и голосовые ассистенты. Прямые сервисные
вызовы из автоматизаций по-прежнему проходят — если автоматизация меняет
режим во время готовки, ответственность на её авторе.

## Безопасность

- Скороварка управляет нагревом и давлением. Проект **не** обходит
  предохранители: команда уходит в штатную прошивку, которая сама решает,
  можно ли стартовать.
- Запускайте только с водой (или водой с продуктами), с закрытой и запертой
  крышкой, и не оставляйте процесс без присмотра.
- `set_start` использует `cookCode` — профиль нагрева, привязанный к модели.
  Не переносите его на другую скороварку без проверки.
- `/config/.mijia.auth.json` содержит `serviceToken`, `ssecurity` и `passToken`.
  Не коммитьте его, не публикуйте и не вставляйте в issue.
- QR-код авторизации — ключ входа в аккаунт. Он отдаётся только через
  аутентифицированный `camera`-proxy Home Assistant.

## Ограничения

- Эндпоинты Xiaomi (`account.xiaomi.com`, `api.mijia.tech`) не документированы и
  могут измениться.
- QR-вход требует приложение Mi Home на телефоне с тем же аккаунтом.
- Капча и 2FA в QR-потоке не обрабатываются.
- Срок жизни сессии ~30 дней; при отзыве `passToken` нужен ручной QR.
- Интеграция не переводит интерфейс самой скороварки.
- HACS устанавливает только основную интеграцию; `mijia_auth` ставится вручную.

## Другие модели

Проект можно использовать как каркас для другой miIO-скороварки: заменить карты
статусов/режимов/вкусов, `cookCode`, сигнатуру `set_start`, каталог рецептов и
Jinja-тексты дашборда.

Подробно: [docs/porting-other-cookers.md](docs/porting-other-cookers.md).

## Для AI-агентов

- [docs/install-agents.md](docs/install-agents.md) — пошаговый протокол для
  OpenCode, Claude Code, Codex, Cursor и других агентов;
- [AGENTS.md](AGENTS.md) — правила репозитория;
- [llms.txt](llms.txt) — карта документации для LLM.

## Поддержка

- Баги и предложения: [Issues](https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru/issues).
- Перед созданием issue прочитайте [docs/install-human.md](docs/install-human.md).
- Удалите из логов токены, IP, DID, QR и содержимое auth-файла.
- Это community-проект, не связанный с Xiaomi/Mijia.

## Лицензия

MIT. Оригинальный копирайт upstream
[`931122/chunmi_pre_cooker_eh1`](https://github.com/931122/chunmi_pre_cooker_eh1)
сохранён в [LICENSE](LICENSE).

Не связано с Xiaomi, Mijia или Mi Home. Используйте на свой риск.

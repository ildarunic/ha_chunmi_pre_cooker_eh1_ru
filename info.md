# Chunmi Pre Cooker EH1

Интеграция Home Assistant для **Xiaomi Mijia Electric Pressure Cooker 5L**
(`chunmi.pre_cooker.eh1`, YLG01CM): запуск через облако Mijia, QR-авторизация и
русский дашборд с текстовыми сценариями готовки.

![Дашборд](docs/screenshots/dashboard-standby.png?v=20261208)

## Главное

- **Текстовый сценарий готовки**: время, ингредиенты, шаги и советы для
  выбранного режима.
- **Запуск и остановка из HA** с автоматическим fallback через
  `api.mijia.tech` (`sid=mijia`).
- **`mijia_auth`**: QR-вход, ежедневное продление токена, статус сессии.
- **Защита от дурака**: во время готовки настройки и кнопки запуска скрыты.
- **Без кастомной прошивки**: предохранители устройства не меняются.

## Установка

1. HACS → **Custom repositories**.
2. Добавьте `https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru`,
   категория **Integration**.
3. Установите **Chunmi Pre Cooker** и перезапустите HA.
4. Скопируйте `extra_components/mijia_auth` в
   `<config>/custom_components/mijia_auth` и перезапустите HA.
5. Добавьте интеграции **Chunmi** и **Mijia Auth**, отсканируйте QR в Mi Home.

Подробно: [docs/install-human.md](docs/install-human.md).

## Ссылки

- [README.md](README.md) — полное описание.
- [docs/install-agents.md](docs/install-agents.md) — установка агентом.
- [docs/porting-other-cookers.md](docs/porting-other-cookers.md) — другие модели.
- [Issues](https://github.com/ildarunic/ha_chunmi_pre_cooker_eh1_ru/issues).

MIT. Community-проект, не связан с Xiaomi/Mijia.

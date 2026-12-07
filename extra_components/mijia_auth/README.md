# Mijia Auth

Отдельный компонент авторизации Xiaomi/Mijia для этого проекта.

Он не устанавливается через HACS вместе с `chunmi_pre_cooker`: HACS ставит из
одного репозитория только одну интеграцию. Скопируйте каталог вручную:

```text
extra_components/mijia_auth  ->  <config>/custom_components/mijia_auth
```

Перезапустите Home Assistant и добавьте интеграцию **Mijia Auth**.

Что делает:

- читает `/config/.mijia.auth.json` (путь настраивается);
- раз в сутки молча продлевает `serviceToken` через `passToken`;
- показывает статус сессии `sensor.mijia_auth_auth_status`;
- отдаёт QR для входа через `camera.mijia_auth_qr_code`;
- при истечении сессии предлагает войти заново.

Подробная инструкция:
[../../docs/install-human.md](../../docs/install-human.md).

Не публикуйте auth-файл, QR-код и токены.

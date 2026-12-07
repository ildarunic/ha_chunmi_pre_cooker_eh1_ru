"""Mijia cloud authorization manager.

Handles:
  * loading and validating /config/.mijia.auth.json;
  * silent refresh through the account service (passToken);
  * QR login through account.xiaomi.com (sid=mijia);
  * a short-lived in-memory QR image for the HA camera entity;
  * persistent notifications and a daily refresh schedule.

The manager never logs tokens or the auth file contents.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import tempfile
import time
from datetime import timedelta
from typing import Any, Final
from urllib.parse import parse_qs, urlencode, urlparse

import aiohttp
from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    DOMAIN,
    EXPIRING_DAYS,
    REFRESH_INTERVAL_DAYS,
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_EXPIRING,
    STATE_OK,
    STATE_QR_PENDING,
    STATE_QR_READY,
    STATE_UNKNOWN,
)

_LOGGER = logging.getLogger(__name__)

SERVICE_LOGIN = "https://account.xiaomi.com/pass/serviceLogin"
LOGIN_URL = "https://account.xiaomi.com/longPolling/loginUrl"

# Persistent notification texts. The integration has no config UI language of
# its own, so it follows the Home Assistant instance language.
_MESSAGES: Final[dict[str, dict[str, str]]] = {
    "en": {
        "title_expired": "Mijia: authorization required",
        "title_qr": "Mijia: scan the QR code",
        "title_error": "Mijia: authorization error",
        "expired": (
            "The Mijia session has expired. Press «Mijia: sign in again» and scan "
            "the QR code in the Mi Home app."
        ),
        "qr": "The QR code is ready. Scan it in the Mi Home app; it is valid for about 2 minutes.",
        "error": (
            "Could not refresh the Mijia authorization: {error}. "
            "Press «Mijia: sign in again» and scan the QR code."
        ),
        "open_dashboard": "Open the dashboard",
    },
    "ru": {
        "title_expired": "Mijia: нужна авторизация",
        "title_qr": "Mijia: отсканируйте QR",
        "title_error": "Mijia: ошибка авторизации",
        "expired": (
            "Авторизация Mijia истекла. Нажмите «Mijia: войти заново» и "
            "отсканируйте QR-код в приложении Mi Home."
        ),
        "qr": "QR готов. Отсканируйте его в Mi Home, код действует около 2 минут.",
        "error": (
            "Не удалось обновить авторизацию Mijia: {error}. "
            "Нажмите «Mijia: войти заново» и отсканируйте QR-код."
        ),
        "open_dashboard": "Открыть дашборд",
    },
}


class MijiaAuthError(Exception):
    """The Xiaomi account rejected the session and a QR login is required."""


def _parse_json(text: str) -> dict:
    return json.loads(text.replace("&&&START&&&", ""))


def _find_cookie(session: aiohttp.ClientSession, name: str) -> str | None:
    for cookie in session.cookie_jar:
        if cookie.key == name:
            return cookie.value
    return None


class MijiaAuthManager(DataUpdateCoordinator[dict[str, Any]]):
    """Central manager for the Mijia auth file and QR login flow."""

    def __init__(
        self,
        hass: HomeAssistant,
        auth_path: str,
        locale: str = "en_GB",
        dashboard_path: str | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{abs(hash(auth_path))}",
            update_interval=None,
        )
        self.hass = hass
        self.auth_path = auth_path
        self.locale = locale
        self.dashboard_path = (dashboard_path or "").strip() or None
        self._auth: dict[str, Any] | None = None
        self._identity: dict[str, str] | None = None
        self._state: str = STATE_UNKNOWN
        self._last_error: str | None = None
        self._qr_png: bytes | None = None
        self._qr_expires_at: float | None = None
        self._task: asyncio.Task | None = None
        self._refresh_unsub = None
        self._notification_id = f"{DOMAIN}_{abs(hash(auth_path))}"
        self.data = self._snapshot()

    # ------------------------------------------------------------------ state
    @property
    def state(self) -> str:
        return self._state

    @property
    def qr_png(self) -> bytes | None:
        if self._state != STATE_QR_READY or not self._qr_png:
            return None
        if self._qr_expires_at and time.time() > self._qr_expires_at + 5:
            return None
        return self._qr_png

    @property
    def auth(self) -> dict[str, Any] | None:
        return self._auth

    def _snapshot(self) -> dict[str, Any]:
        expires_at = None
        days_left = None
        if self._auth and self._auth.get("expireTime"):
            try:
                expires_at = float(self._auth["expireTime"]) / 1000
                days_left = (expires_at - time.time()) / 86400
            except (TypeError, ValueError):
                pass
        return {
            "state": self._state,
            "expires_at": expires_at,
            "days_left": days_left,
            "last_error": self._last_error,
            "qr_expires_at": self._qr_expires_at,
            "auth_path": self.auth_path,
            "has_qr": self.qr_png is not None,
        }

    def _publish(self) -> None:
        self.async_set_updated_data(self._snapshot())

    def _recompute_state(self) -> None:
        if not self._auth:
            self._state = STATE_EXPIRED
            return
        expires = self._auth.get("expireTime")
        if not expires:
            self._state = STATE_OK
            return
        try:
            days = (float(expires) / 1000 - time.time()) / 86400
        except (TypeError, ValueError):
            self._state = STATE_OK
            return
        if days <= 0:
            self._state = STATE_EXPIRED
        elif days <= EXPIRING_DAYS:
            self._state = STATE_EXPIRING
        else:
            self._state = STATE_OK

    # -------------------------------------------------------------- lifecycle
    async def async_setup(self) -> None:
        """Load the auth file and schedule the daily refresh."""
        await self.async_load()
        self._refresh_unsub = async_track_time_interval(
            self.hass,
            self._async_daily_refresh,
            timedelta(days=REFRESH_INTERVAL_DAYS),
        )
        if self._state in (STATE_EXPIRED, STATE_EXPIRING):
            await self.async_refresh_silent()
        elif self._state == STATE_UNKNOWN:
            self._notify_expired()

    async def async_unload(self) -> None:
        """Cancel background work and remove the notification."""
        await self._cancel_task()
        if self._refresh_unsub:
            self._refresh_unsub()
            self._refresh_unsub = None
        self._dismiss_notification()
        await self.async_shutdown()

    async def async_load(self) -> None:
        """Read the auth file from disk."""
        try:
            auth = await self.hass.async_add_executor_job(self._read_auth)
        except FileNotFoundError:
            self._auth = None
            self._identity = self._generate_identity()
            self._state = STATE_EXPIRED
            self._last_error = f"auth file not found: {self.auth_path}"
            self._publish()
            return
        except Exception as err:  # noqa: BLE001
            self._auth = None
            self._identity = self._generate_identity()
            self._state = STATE_ERROR
            self._last_error = f"{type(err).__name__}: {err}"
            self._publish()
            return

        self._auth = auth
        self._identity = self._identity_from_auth(auth)
        changed = False
        for key in ("ua", "deviceId", "pass_o"):
            if not auth.get(key):
                auth[key] = self._identity[key]
                changed = True
        if changed:
            await self._save_auth(auth)
        self._recompute_state()
        self._publish()

    # ------------------------------------------------------------------ auth
    def _read_auth(self) -> dict:
        with open(self.auth_path, encoding="utf-8") as f:
            auth = json.load(f)
        for key in ("userId", "cUserId", "ssecurity", "serviceToken"):
            if not auth.get(key):
                raise ValueError(f"auth file missing {key}")
        return auth

    async def _save_auth(self, auth: dict) -> None:
        def _write() -> None:
            directory = os.path.dirname(self.auth_path) or "."
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(
                dir=directory, prefix=".mijia-auth-", suffix=".tmp"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(auth, f, ensure_ascii=False, indent=2)
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
                os.replace(tmp, self.auth_path)
            except Exception:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise

        await self.hass.async_add_executor_job(_write)

    def _generate_identity(self) -> dict[str, str]:
        pass_o = "".join(random.choices("0123456789abcdef", k=16))
        region = self.locale.split("_")[1] if "_" in self.locale else "CN"

        def hx(n: int) -> str:
            return "".join(random.choices("0123456789ABCDEF", k=n))

        ua_id1, ua_id2, ua_id3, ua_id4 = hx(40), hx(32), hx(32), hx(40)
        ua = (
            "Android-15-11.0.701-Xiaomi-23046RP50C-OS2.0.212.0.VMYCNXM-"
            f"{ua_id1}-{region}-{ua_id3}-{ua_id2}-SmartHome-MI_APP_STORE-"
            f"{ua_id1}|{ua_id4}|{pass_o}-64"
        )
        device_id = "".join(
            random.choices(
                "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-",
                k=16,
            )
        )
        return {"ua": ua, "deviceId": device_id, "pass_o": pass_o}

    def _identity_from_auth(self, auth: dict) -> dict[str, str]:
        generated = self._generate_identity()
        identity = {
            "ua": auth.get("ua") or generated["ua"],
            "deviceId": auth.get("deviceId") or generated["deviceId"],
            "pass_o": auth.get("pass_o"),
        }
        if not identity["pass_o"] and identity["ua"]:
            parts = identity["ua"].split("|")
            if len(parts) >= 3 and parts[-1].endswith("-64"):
                identity["pass_o"] = parts[-1][:-3]
        if not identity["pass_o"]:
            identity["pass_o"] = generated["pass_o"]
        return identity

    def _headers(self) -> dict[str, str]:
        assert self._identity is not None
        return {
            "User-Agent": self._identity["ua"],
            "Accept-Encoding": "gzip",
            "Content-Type": "application/x-www-form-urlencoded",
            "Connection": "keep-alive",
        }

    def _cookies(self) -> dict[str, str]:
        assert self._identity is not None
        cookies = {
            "deviceId": self._identity["deviceId"],
            "pass_o": self._identity["pass_o"],
            "uLocale": self.locale,
        }
        if self._auth:
            cookies.update(
                {
                    "passToken": str(self._auth.get("passToken") or ""),
                    "userId": str(self._auth.get("userId") or ""),
                    "cUserId": str(self._auth.get("cUserId") or ""),
                }
            )
        return cookies

    def _session(self) -> aiohttp.ClientSession:
        return aiohttp.ClientSession(
            cookie_jar=aiohttp.CookieJar(unsafe=True),
            timeout=aiohttp.ClientTimeout(total=30),
        )

    async def async_refresh_silent(self) -> bool:
        """Refresh serviceToken through the stored passToken."""
        if not self._auth or not self._auth.get("passToken"):
            self._state = STATE_EXPIRED
            self._last_error = "passToken is missing"
            self._publish()
            self._notify_expired()
            return False

        try:
            async with self._session() as session:
                url = (
                    f"{SERVICE_LOGIN}?_json=true&sid=mijia"
                    f"&_locale={self.locale}"
                )
                async with session.get(
                    url, headers=self._headers(), cookies=self._cookies()
                ) as resp:
                    data = _parse_json(await resp.text())
                location = data.get("location")
                if data.get("code") != 0 or not location or not data.get("ssecurity"):
                    raise MijiaAuthError("silent refresh was rejected")
                async with session.get(
                    location,
                    headers=self._headers(),
                    cookies=self._cookies(),
                ) as resp:
                    if resp.status != 200:
                        raise MijiaAuthError(f"STS HTTP {resp.status}")
                    token = resp.cookies.get("serviceToken") or _find_cookie(
                        session, "serviceToken"
                    )
                    if not token:
                        raise MijiaAuthError("STS did not return serviceToken")
                    auth = dict(self._auth)
                    auth.update(self._identity or {})
                    auth["ssecurity"] = data["ssecurity"]
                    auth["serviceToken"] = token
                    auth["expireTime"] = int((time.time() + 30 * 86400) * 1000)
                    auth["saveTime"] = int(time.time() * 1000)
                    for cookie in session.cookie_jar:
                        if cookie.key in (
                            "serviceToken",
                            "yetAnotherServiceToken",
                            "userId",
                            "cUserId",
                            "passToken",
                            "psecurity",
                            "nonce",
                        ):
                            auth[cookie.key] = cookie.value
            await self._save_auth(auth)
            self._auth = auth
            self._state = STATE_OK
            self._last_error = None
            self._publish()
            self._dismiss_notification()
            _LOGGER.info("Mijia auth token refreshed")
            return True
        except MijiaAuthError as err:
            self._state = STATE_EXPIRED
            self._last_error = str(err)
            self._publish()
            self._notify_expired()
            _LOGGER.warning("Mijia silent refresh rejected: %s", err)
            return False
        except Exception as err:  # noqa: BLE001
            self._state = STATE_ERROR
            self._last_error = f"{type(err).__name__}: {err}"
            self._publish()
            self._notify_error()
            _LOGGER.warning("Mijia silent refresh failed: %s", err)
            return False

    # ------------------------------------------------------------------- QR
    async def async_start_qr(self) -> None:
        """Start a QR login flow and publish the QR to the camera entity."""
        await self._cancel_task()

        if self._auth and await self.async_refresh_silent():
            return

        self._state = STATE_QR_PENDING
        self._qr_png = None
        self._qr_expires_at = None
        self._last_error = None
        self._publish()

        try:
            qr = await self._async_get_qr()
        except Exception as err:  # noqa: BLE001
            self._state = STATE_ERROR
            self._last_error = f"{type(err).__name__}: {err}"
            self._publish()
            self._notify_error()
            _LOGGER.warning("Mijia QR request failed: %s", err)
            return

        self._qr_png = qr["png"]
        self._qr_expires_at = time.time() + qr["timeout"]
        self._state = STATE_QR_READY
        self._publish()
        self._notify_qr()
        self._task = self.hass.async_create_task(
            self._async_long_poll(qr["lp"], qr["timeout"])
        )

    async def _async_get_qr(self) -> dict:
        async with self._session() as session:
            url = f"{SERVICE_LOGIN}?_json=true&sid=mijia&_locale={self.locale}"
            async with session.get(
                url, headers=self._headers(), cookies=self._cookies()
            ) as resp:
                data = _parse_json(await resp.text())
            location = data.get("location")
            if not location:
                raise MijiaAuthError("serviceLogin did not return a location")

            params = {
                k: v[0]
                for k, v in parse_qs(urlparse(location).query).items()
                if v
            }
            params.update(
                {
                    "theme": "",
                    "bizDeviceType": "",
                    "_hasLogo": "false",
                    "_qrsize": "240",
                    "_dc": str(int(time.time() * 1000)),
                }
            )
            login_url = f"{LOGIN_URL}?{urlencode(params)}"
            async with session.get(login_url, headers=self._headers()) as resp:
                qr = _parse_json(await resp.text())
            if not qr.get("qr") or not qr.get("lp"):
                raise MijiaAuthError("QR login URL failed")
            async with session.get(qr["qr"], headers=self._headers()) as resp:
                if resp.status != 200:
                    raise MijiaAuthError(f"QR image HTTP {resp.status}")
                png = await resp.read()
            return {
                "png": png,
                "lp": qr["lp"],
                "timeout": int(qr.get("timeout", 120)),
            }

    async def _async_long_poll(self, lp: str, timeout: int) -> None:
        try:
            async with self._session() as session:
                request_timeout = aiohttp.ClientTimeout(
                    total=timeout + 20, sock_read=timeout + 20
                )
                async with session.get(
                    lp, headers=self._headers(), timeout=request_timeout
                ) as resp:
                    if resp.status != 200:
                        raise MijiaAuthError(f"long-poll HTTP {resp.status}")
                    data = _parse_json(await resp.text())

                location = data.get("location")
                if (
                    not location
                    or not data.get("ssecurity")
                    or not data.get("userId")
                    or not data.get("cUserId")
                ):
                    raise MijiaAuthError("QR login response is incomplete")

                async with session.get(location, headers=self._headers()) as resp:
                    if resp.status != 200:
                        raise MijiaAuthError(f"STS HTTP {resp.status}")
                    token = resp.cookies.get("serviceToken") or _find_cookie(
                        session, "serviceToken"
                    )
                    if not token:
                        raise MijiaAuthError("STS did not return serviceToken")

                    auth = dict(self._auth or {})
                    auth.update(self._identity or {})
                    auth.update(
                        {
                            "userId": data["userId"],
                            "cUserId": data["cUserId"],
                            "ssecurity": data["ssecurity"],
                            "serviceToken": token,
                            "passToken": data.get("passToken")
                            or auth.get("passToken"),
                            "psecurity": data.get("psecurity"),
                            "nonce": data.get("nonce"),
                            "expireTime": int(
                                (time.time() + 30 * 86400) * 1000
                            ),
                            "saveTime": int(time.time() * 1000),
                        }
                    )
                    for cookie in session.cookie_jar:
                        if cookie.key in (
                            "serviceToken",
                            "yetAnotherServiceToken",
                            "userId",
                            "cUserId",
                            "passToken",
                            "psecurity",
                            "nonce",
                        ):
                            auth[cookie.key] = cookie.value

            await self._save_auth(auth)
            self._auth = auth
            self._state = STATE_OK
            self._last_error = None
            self._qr_png = None
            self._qr_expires_at = None
            self._publish()
            self._dismiss_notification()
            _LOGGER.info("Mijia auth updated through QR login")
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            self._state = STATE_EXPIRED
            self._last_error = f"{type(err).__name__}: {err}"
            self._qr_png = None
            self._qr_expires_at = None
            self._publish()
            self._notify_error()
            _LOGGER.warning("Mijia QR login failed: %s", err)
        finally:
            self._task = None

    async def _cancel_task(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    # -------------------------------------------------------- daily refresh
    async def _async_daily_refresh(self, now) -> None:
        if self._state in (STATE_QR_PENDING, STATE_QR_READY):
            return
        if self._auth:
            await self.async_refresh_silent()
        else:
            self._notify_expired()

    # ---------------------------------------------------------- notifications
    def _msg(self, key: str) -> str:
        language = (getattr(self.hass.config, "language", None) or "en")[:2].lower()
        return _MESSAGES.get(language, _MESSAGES["en"])[key]

    def _notify(self, title_key: str, text: str) -> None:
        body = text
        if self.dashboard_path:
            body = f"{text}\n\n[{self._msg('open_dashboard')}]({self.dashboard_path})"
        persistent_notification.async_create(
            self.hass,
            body,
            title=self._msg(title_key),
            notification_id=self._notification_id,
        )

    def _notify_expired(self) -> None:
        self._notify("title_expired", self._msg("expired"))

    def _notify_qr(self) -> None:
        self._notify("title_qr", self._msg("qr"))

    def _notify_error(self) -> None:
        text = self._msg("error").format(error=self._last_error or "unknown error")
        self._notify("title_error", text)

    def _dismiss_notification(self) -> None:
        persistent_notification.async_dismiss(self.hass, self._notification_id)

"""Mijia-cloud RPC fallback for the Chunmi cooker.

The cooker firmware rejects unauthenticated local miIO writes with code [4].
Mi Home starts it through the modern cloud gateway:

    POST https://api.mijia.tech/app/home/rpc/{did}

with RC4-encrypted, signed form fields.  This module is a minimal client for
that gateway.  It only reads a locally stored auth file, so it never performs
an interactive login inside Home Assistant.

Auth file: <config>/.mijia.auth.json, produced by
`private/xiaomi_mijia_probe.py` (QR login, sid=mijia).  Treat it as a secret.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import time

import aiohttp

API = "https://api.mijia.tech/app"
ACCESS_KEY = "IOS00026747c5acafc2"
DEFAULT_AUTH_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", ".mijia.auth.json")
)


class MijiaCloudError(Exception):
    """Cloud request failed."""


class MijiaAuthError(MijiaCloudError):
    """Cloud session is missing or expired; re-login is required."""


def _is_auth_error(code, message: str) -> bool:
    if code in (401, 403, -1, -100, -101):
        return True
    text = str(message or "").lower()
    return any(
        word in text
        for word in ("auth", "login", "token", "expired", "unauthorized", "session")
    )


def _rc4(key: bytes, data: bytes) -> bytes:
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 0xFF
        s[i], s[j] = s[j], s[i]
    i = j = 0
    for _ in range(1024):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    for byte in data:
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out.append(byte ^ s[(s[i] + s[j]) & 0xFF])
    return bytes(out)


def _encrypt(password_b64: str, payload: str) -> str:
    return base64.b64encode(
        _rc4(base64.b64decode(password_b64), payload.encode())
    ).decode()


def _decrypt(ssecurity: str, nonce: str, payload: str) -> str:
    snonce = base64.b64encode(
        hashlib.sha256(
            base64.b64decode(ssecurity) + base64.b64decode(nonce)
        ).digest()
    ).decode()
    raw = _rc4(base64.b64decode(snonce), base64.b64decode(payload))
    try:
        return raw.decode()
    except UnicodeDecodeError:
        return gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb").read().decode()


def _sign(uri: str, signed_nonce: str, params: dict) -> str:
    parts = ["POST", uri]
    for k, v in params.items():
        parts.append(f"{k}={v}")
    parts.append(signed_nonce)
    return base64.b64encode(
        hashlib.sha1("&".join(parts).encode()).digest()
    ).decode()


class MijiaCloud:
    """Minimal client for api.mijia.tech home/rpc."""

    def __init__(self, auth_path: str = DEFAULT_AUTH_PATH):
        self.auth_path = auth_path
        self._auth = None

    @property
    def loaded(self) -> bool:
        return self._auth is not None

    def load(self) -> dict:
        if self._auth:
            return self._auth
        if not os.path.exists(self.auth_path):
            raise MijiaCloudError(f"auth file not found: {self.auth_path}")
        with open(self.auth_path, encoding="utf-8") as f:
            auth = json.load(f)
        for key in ("userId", "cUserId", "ssecurity", "serviceToken", "deviceId", "ua"):
            if not auth.get(key):
                raise MijiaCloudError(f"auth file missing {key}")
        self._auth = auth
        return auth

    def reload(self) -> dict:
        """Drop the cached auth and read the file again."""
        self._auth = None
        return self.load()

    async def home_rpc(self, session: aiohttp.ClientSession, did, method: str, params):
        auth = self.load()
        uri = f"/home/rpc/{did}"
        payload = json.dumps(
            {"id": 1, "method": method, "accessKey": ACCESS_KEY, "params": params},
            separators=(",", ":"),
        )
        nonce = base64.b64encode(
            os.urandom(8) + int(time.time() / 60).to_bytes(4, "big")
        ).decode()
        snonce = base64.b64encode(
            hashlib.sha256(
                base64.b64decode(auth["ssecurity"]) + base64.b64decode(nonce)
            ).digest()
        ).decode()
        data = {"data": payload}
        data["rc4_hash__"] = _sign(uri, snonce, data)
        for k, v in list(data.items()):
            data[k] = _encrypt(snonce, v)
        data.update(
            {
                "signature": _sign(uri, snonce, data),
                "ssecurity": auth["ssecurity"],
                "_nonce": nonce,
            }
        )
        headers = {
            "User-Agent": auth["ua"],
            "Content-Type": "application/x-www-form-urlencoded",
            "miot-encrypt-algorithm": "ENCRYPT-RC4",
            "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
        }
        cookies = {
            "userId": str(auth["userId"]),
            "cUserId": str(auth["cUserId"]),
            "serviceToken": auth["serviceToken"],
            "yetAnotherServiceToken": auth["serviceToken"],
            "PassportDeviceId": auth["deviceId"],
            "channel": "MI_APP_STORE",
        }
        timeout = aiohttp.ClientTimeout(total=20)
        async with session.post(
            API + uri, data=data, headers=headers, cookies=cookies, timeout=timeout
        ) as resp:
            text = await resp.text()
            if resp.status != 200:
                if resp.status in (401, 403) or _is_auth_error(resp.status, text):
                    raise MijiaAuthError(f"HTTP {resp.status}: {text[:300]}")
                raise MijiaCloudError(f"HTTP {resp.status}: {text[:300]}")
        try:
            body = json.loads(text)
        except json.JSONDecodeError:
            body = json.loads(_decrypt(auth["ssecurity"], nonce, text))
        if body.get("code", 0) != 0:
            code = body.get("code")
            message = body.get("message") or body.get("desc") or "unknown"
            if _is_auth_error(code, message):
                raise MijiaAuthError(f"code {code}: {message}")
            raise MijiaCloudError(f"code {code}: {message}")
        return body.get("result")

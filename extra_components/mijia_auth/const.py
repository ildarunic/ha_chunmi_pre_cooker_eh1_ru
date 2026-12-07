"""Constants for the Mijia Auth integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "mijia_auth"

CONF_AUTH_PATH: Final = "auth_path"
CONF_LOCALE: Final = "locale"
CONF_DASHBOARD_PATH: Final = "dashboard_path"
DEFAULT_LOCALE: Final = "en_GB"
DEFAULT_DASHBOARD_PATH: Final = "/lovelace"

STATE_UNKNOWN: Final = "unknown"
STATE_OK: Final = "ok"
STATE_EXPIRING: Final = "expiring"
STATE_EXPIRED: Final = "expired"
STATE_QR_PENDING: Final = "qr_pending"
STATE_QR_READY: Final = "qr_ready"
STATE_ERROR: Final = "error"

EXPIRING_DAYS: Final = 3
REFRESH_INTERVAL_DAYS: Final = 1

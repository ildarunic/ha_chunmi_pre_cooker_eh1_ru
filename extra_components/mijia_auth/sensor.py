"""Sensor with the Mijia auth status."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .auth_manager import MijiaAuthManager
from .const import (
    DOMAIN,
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_EXPIRING,
    STATE_OK,
    STATE_QR_PENDING,
    STATE_QR_READY,
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Mijia auth status sensor."""
    manager: MijiaAuthManager = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities([MijiaAuthStatusSensor(manager)])


ICONS = {
    STATE_OK: "mdi:shield-check",
    STATE_EXPIRING: "mdi:shield-alert",
    STATE_EXPIRED: "mdi:shield-off",
    STATE_QR_PENDING: "mdi:qrcode-scan",
    STATE_QR_READY: "mdi:qrcode",
    STATE_ERROR: "mdi:shield-alert-outline",
}


class MijiaAuthStatusSensor(CoordinatorEntity[MijiaAuthManager], SensorEntity):
    """Diagnostic sensor for the Mijia cloud session."""

    _attr_has_entity_name = True
    _attr_translation_key = "auth_status"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, manager: MijiaAuthManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{DOMAIN}_auth_status"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "mijia_auth")},
            "name": "Mijia Auth",
            "manufacturer": "Xiaomi",
            "model": "Cloud authorization",
        }

    @property
    def native_value(self) -> str:
        return self.coordinator.data.get("state", "unknown")

    @property
    def icon(self) -> str:
        return ICONS.get(self.native_value, "mdi:shield-key")

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data
        days_left = data.get("days_left")
        return {
            "auth_path": data.get("auth_path"),
            "expires_at": data.get("expires_at"),
            "days_left": round(days_left, 1) if days_left is not None else None,
            "last_error": data.get("last_error"),
            "qr_expires_at": data.get("qr_expires_at"),
            "has_qr": data.get("has_qr"),
        }

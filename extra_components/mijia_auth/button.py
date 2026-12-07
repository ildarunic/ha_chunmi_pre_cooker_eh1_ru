"""Buttons for Mijia Auth."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .auth_manager import MijiaAuthManager
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Mijia Auth buttons."""
    manager: MijiaAuthManager = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities(
        [
            MijiaReloginButton(manager),
            MijiaRefreshButton(manager),
        ]
    )


class MijiaAuthButtonBase(CoordinatorEntity[MijiaAuthManager], ButtonEntity):
    """Base class for Mijia Auth buttons."""

    _attr_has_entity_name = True

    def __init__(self, manager: MijiaAuthManager) -> None:
        super().__init__(manager)

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "mijia_auth")},
            "name": "Mijia Auth",
            "manufacturer": "Xiaomi",
            "model": "Cloud authorization",
        }


class MijiaReloginButton(MijiaAuthButtonBase):
    """Start a QR login flow."""

    _attr_translation_key = "relogin"
    _attr_icon = "mdi:qrcode-scan"

    def __init__(self, manager: MijiaAuthManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{DOMAIN}_relogin"

    async def async_press(self) -> None:
        await self.coordinator.async_start_qr()


class MijiaRefreshButton(MijiaAuthButtonBase):
    """Silently refresh the service token."""

    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager: MijiaAuthManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{DOMAIN}_refresh"

    async def async_press(self) -> None:
        await self.coordinator.async_refresh_silent()

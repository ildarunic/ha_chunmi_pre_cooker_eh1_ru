"""Camera entity that displays the Mijia login QR code."""

from __future__ import annotations

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .auth_manager import MijiaAuthManager
from .const import DOMAIN, STATE_QR_READY


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Mijia QR camera."""
    manager: MijiaAuthManager = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities([MijiaQrCamera(manager)])


class MijiaQrCamera(CoordinatorEntity[MijiaAuthManager], Camera):
    """Authenticated camera entity with the current login QR."""

    _attr_has_entity_name = True
    _attr_translation_key = "qr"
    _attr_icon = "mdi:qrcode"
    _attr_supported_features = CameraEntityFeature(0)

    def __init__(self, manager: MijiaAuthManager) -> None:
        super().__init__(manager)
        Camera.__init__(self)
        self._attr_unique_id = f"{DOMAIN}_qr"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "mijia_auth")},
            "name": "Mijia Auth",
            "manufacturer": "Xiaomi",
            "model": "Cloud authorization",
        }

    @property
    def available(self) -> bool:
        return (
            self.coordinator.state == STATE_QR_READY
            and self.coordinator.qr_png is not None
        )

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        return self.coordinator.qr_png

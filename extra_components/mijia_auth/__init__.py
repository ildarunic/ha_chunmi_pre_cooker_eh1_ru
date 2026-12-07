"""Mijia Auth integration for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .auth_manager import MijiaAuthManager
from .const import CONF_AUTH_PATH, CONF_DASHBOARD_PATH, CONF_LOCALE, DEFAULT_LOCALE, DOMAIN

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BUTTON, Platform.CAMERA, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Mijia Auth from a config entry."""
    auth_path = entry.data[CONF_AUTH_PATH]
    locale = entry.data.get(CONF_LOCALE, DEFAULT_LOCALE)
    dashboard_path = entry.options.get(CONF_DASHBOARD_PATH)
    if dashboard_path is None:
        dashboard_path = entry.data.get(CONF_DASHBOARD_PATH)

    manager = MijiaAuthManager(hass, auth_path, locale, dashboard_path)
    await manager.async_setup()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry after options changed (dashboard path)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        manager: MijiaAuthManager = hass.data[DOMAIN].pop(entry.entry_id)
        await manager.async_unload()
    return unload_ok

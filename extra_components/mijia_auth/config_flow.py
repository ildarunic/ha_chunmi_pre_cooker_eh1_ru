"""Config flow for Mijia Auth."""

from __future__ import annotations

import os

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback

from .const import (
    CONF_AUTH_PATH,
    CONF_DASHBOARD_PATH,
    CONF_LOCALE,
    DEFAULT_DASHBOARD_PATH,
    DEFAULT_LOCALE,
    DOMAIN,
)


class MijiaAuthConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Mijia Auth."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            path = user_input[CONF_AUTH_PATH].strip()
            if not os.path.isabs(path):
                path = self.hass.config.path(path)
            return self.async_create_entry(
                title="Mijia Auth",
                data={
                    CONF_AUTH_PATH: path,
                    CONF_LOCALE: user_input.get(CONF_LOCALE, DEFAULT_LOCALE),
                    CONF_DASHBOARD_PATH: user_input.get(
                        CONF_DASHBOARD_PATH, DEFAULT_DASHBOARD_PATH
                    ).strip(),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_AUTH_PATH,
                        default=self.hass.config.path(".mijia.auth.json"),
                    ): str,
                    vol.Optional(CONF_LOCALE, default=DEFAULT_LOCALE): str,
                    vol.Optional(
                        CONF_DASHBOARD_PATH, default=DEFAULT_DASHBOARD_PATH
                    ): str,
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow."""
        return MijiaAuthOptionsFlow(config_entry)


class MijiaAuthOptionsFlow(config_entries.OptionsFlow):
    """Options: where the dashboard with the QR card lives."""

    def __init__(self, entry: config_entries.ConfigEntry | None = None) -> None:
        self._entry = entry

    @property
    def _config_entry(self) -> config_entries.ConfigEntry:
        return self._entry or self.config_entry

    async def async_step_init(self, user_input=None):
        """Manage the dashboard path."""
        entry = self._config_entry
        current = (
            entry.options.get(CONF_DASHBOARD_PATH)
            or entry.data.get(CONF_DASHBOARD_PATH)
            or DEFAULT_DASHBOARD_PATH
        )

        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_DASHBOARD_PATH: user_input.get(
                        CONF_DASHBOARD_PATH, DEFAULT_DASHBOARD_PATH
                    ).strip(),
                },
            )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_DASHBOARD_PATH, default=current): str,
                }
            ),
        )

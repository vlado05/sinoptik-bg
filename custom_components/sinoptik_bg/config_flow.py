"""Config flow for Sinoptik BG."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.core import callback

from .const import CONF_LOCATION, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN


class SinoptikConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Configure a location."""
        errors = {}
        if user_input is not None:
            location = _normalize_location(user_input[CONF_LOCATION])
            if not location:
                errors[CONF_LOCATION] = "invalid_location"
            else:
                await self.async_set_unique_id(location)
                self._abort_if_unique_id_configured()
                title = user_input.get(CONF_NAME) or location
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_LOCATION: location,
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    },
                )

        schema = vol.Schema({
            vol.Required(CONF_LOCATION, default="plovdiv-bulgaria-100728193"): str,
            vol.Optional(CONF_NAME): str,
            vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                vol.Coerce(int), vol.Range(min=5, max=180)
            ),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


def _normalize_location(value: str) -> str | None:
    """Accept a Sinoptik city slug, not an arbitrary URL."""
    value = value.strip()
    if "://" in value:
        parsed = urlsplit(value)
        if parsed.hostname not in ("sinoptik.bg", "www.sinoptik.bg"):
            return None
        value = parsed.path.strip("/").split("/", 1)[0]
    elif value.startswith(("www.sinoptik.bg/", "sinoptik.bg/")):
        value = value.split("/", 1)[1].split("/", 1)[0]
    else:
        value = value.strip("/")
    if not re.fullmatch(r"[a-z0-9-]+", value):
        return None
    return value


class SinoptikOptionsFlow(config_entries.OptionsFlow):
    """Options flow."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    vol.Coerce(int), vol.Range(min=5, max=180)
                )
            }),
        )


@callback
def async_get_options_flow(config_entry):
    return SinoptikOptionsFlow(config_entry)

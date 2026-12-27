"""Setup by address."""

import logging
from ipaddress import IPv6Address, ip_address
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .api import HeliographClient, HeliographError, HeliographInvalidResponse
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


def _clean_host(value: str) -> str | None:
    """Return host[:port], also for a URL pasted from the browser."""
    value = value.strip()
    try:
        if isinstance(ip_address(value), IPv6Address):
            return f"[{value}]"
    except ValueError:
        pass  # Not a bare IP address.
    try:
        return URL(value if "://" in value else f"http://{value}").host_port_subcomponent
    except ValueError:
        return None


class HeliographConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a bridge, or change its address."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the address and check that a bridge answers there."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not (host := _clean_host(user_input[CONF_HOST])):
                errors[CONF_HOST] = "invalid_host"
            else:
                client = HeliographClient(async_get_clientsession(self.hass), host)
                try:
                    bridge = await client.async_get_bridge()
                except HeliographInvalidResponse as err:
                    _LOGGER.debug("%s is not a Heliograph bridge: %s", host, err)
                    errors["base"] = "not_heliograph"
                except HeliographError as err:
                    _LOGGER.debug("Cannot reach %s: %s", host, err)
                    errors["base"] = "cannot_connect"
                else:
                    return await self._async_finish(host, bridge)

        if user_input is None and self.source == SOURCE_RECONFIGURE:
            user_input = dict(self._get_reconfigure_entry().data)
        return self.async_show_form(
            step_id="reconfigure" if self.source == SOURCE_RECONFIGURE else "user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str}), user_input
            ),
            errors=errors,
        )

    async_step_reconfigure = async_step_user

    async def _async_finish(self, host: str, bridge: dict[str, Any]) -> ConfigFlowResult:
        await self.async_set_unique_id(bridge["id"])
        if self.source == SOURCE_RECONFIGURE:
            self._abort_if_unique_id_mismatch(reason="wrong_bridge")
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data_updates={CONF_HOST: host}
            )
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        return self.async_create_entry(
            title=bridge.get("name") or bridge["id"], data={CONF_HOST: host}
        )

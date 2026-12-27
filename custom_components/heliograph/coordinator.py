"""Polling for one Heliograph bridge."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BridgeData, HeliographClient, HeliographError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type HeliographConfigEntry = ConfigEntry[HeliographCoordinator]


class HeliographCoordinator(DataUpdateCoordinator[BridgeData]):
    """Polls the bridge and keeps its devices in the registry."""

    config_entry: HeliographConfigEntry

    def __init__(self, hass: HomeAssistant, entry: HeliographConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL
        )
        self.client = HeliographClient(async_get_clientsession(hass), entry.data[CONF_HOST])

    async def _async_update_data(self) -> BridgeData:
        try:
            data = await self.client.async_get_data()
        except HeliographError as err:
            raise UpdateFailed(str(err)) from err
        # DHCP can hand the address of this bridge to another one.
        if data.bridge["id"] != self.config_entry.unique_id:
            raise UpdateFailed(
                f"Expected bridge {self.config_entry.unique_id}, found {data.bridge['id']}"
            )
        return data

    def device_identifier(self, inverter_id: str) -> tuple[str, str]:
        """Return the registry identifier of an inverter.

        Inverter ids are only unique within one bridge.
        """
        return (DOMAIN, f"{self.config_entry.unique_id}_{inverter_id}")

    @callback
    def async_sync_devices(self) -> None:
        """Create or update the bridge and its inverters in the device registry.

        Runs on every poll: an inverter that sleeps while the bridge boots has no model or
        serial number yet, and a firmware update changes the version of the bridge.
        """
        registry = dr.async_get(self.hass)
        bridge = self.data.bridge
        hub = registry.async_get_or_create(
            config_entry_id=self.config_entry.entry_id,
            identifiers={(DOMAIN, bridge["id"])},
            name=bridge.get("name") or "Heliograph",
            manufacturer="Heliograph open-source project",
            model=bridge.get("board_id"),
            sw_version=bridge.get("firmware_version"),
            configuration_url=f"http://{self.config_entry.data[CONF_HOST]}",
        )
        for position, inverter in enumerate(self.data.inverters.values()):
            identity = inverter.identity
            identifier = self.device_identifier(inverter.id)
            # Absent fields are left out, so that a restarted bridge does not erase known ones.
            known = {
                key: identity[source]
                for key, source in (
                    ("manufacturer", "manufacturer"),
                    ("model", "model"),
                    ("serial_number", "serial_number"),
                    ("sw_version", "firmware_version"),
                    ("hw_version", "hardware_version"),
                )
                if identity.get(source)
            }
            if inverter.label:
                known["name"] = inverter.label
            elif model := identity.get("model"):
                # Identical inverters share a model. Their bus address, the end of the id, tells
                # them apart; the first one goes without, as in the MQTT discovery.
                suffix = f" #{inverter.id.rsplit('-', 1)[-1]}" if position else ""
                known["name"] = f"{model}{suffix}"
            elif not registry.async_get_device_by_identifier(
                identifier, self.config_entry.entry_id
            ):
                known["name"] = identity.get("manufacturer") or inverter.id
            registry.async_get_or_create(
                config_entry_id=self.config_entry.entry_id,
                identifiers={identifier},
                via_device_id=hub.id,
                **known,
            )

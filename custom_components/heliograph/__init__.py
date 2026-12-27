"""Heliograph: solar inverters behind a Heliograph bridge, without an MQTT broker."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import DOMAIN
from .coordinator import HeliographConfigEntry, HeliographCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: HeliographConfigEntry) -> bool:
    """Set up one bridge."""
    coordinator = HeliographCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Before the platforms: their entities attach to devices that must already exist.
    coordinator.async_sync_devices()
    entry.async_on_unload(coordinator.async_add_listener(coordinator.async_sync_devices))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeliographConfigEntry) -> bool:
    """Unload one bridge."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: HeliographConfigEntry, device: DeviceEntry
) -> bool:
    """Allow deleting an inverter that the bridge no longer has."""
    coordinator = entry.runtime_data
    current = {(DOMAIN, entry.unique_id)} | {
        coordinator.device_identifier(inverter_id) for inverter_id in coordinator.data.inverters
    }
    return not device.identifiers & current

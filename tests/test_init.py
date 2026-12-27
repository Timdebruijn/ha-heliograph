import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr

from custom_components.heliograph import async_remove_config_entry_device
from custom_components.heliograph.const import DOMAIN

from .conftest import INVERTER

BRIDGE_ID = "heliograph-a1b2c3"


@pytest.fixture
async def loaded(hass, bridge, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def refresh(hass, entry):
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_entities(hass, loaded):
    power = hass.states.get("sensor.shed_ac_power")
    assert power.state == "0"
    assert power.attributes["device_class"] == "power"
    assert hass.states.get("sensor.shed_total_energy").attributes["state_class"] == (
        "total_increasing"
    )
    assert (
        hass.states.get("sensor.shed_battery_state_of_charge").attributes["device_class"]
        == "battery"
    )
    assert "device_class" not in hass.states.get("sensor.shed_power_limit").attributes
    fault = hass.states.get("binary_sensor.shed_fault")
    assert (fault.state, fault.attributes["device_class"]) == ("off", "problem")
    assert hass.states.get("binary_sensor.shed_inverter_online").state == "on"


async def test_unknown_is_never_zero(hass, bridge, loaded):
    for key in ("ac.power.total", "inverter.fault"):
        bridge.measurements[key] |= {"value": None, "last_value": 1, "stale": True}
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "unknown"
    assert hass.states.get("binary_sensor.shed_fault").state == "unknown"


async def test_inverter_asleep(hass, bridge, loaded):
    bridge.status["devices"][0]["online"] = False
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "unavailable"
    assert hass.states.get("binary_sensor.shed_inverter_online").state == "off"


async def test_bridge_booted_at_night(hass, bridge, entry):
    awake = bridge.measurements
    bridge.measurements = {}
    identity = bridge.device.pop("identity")
    bridge.device["identity"] = {}
    bridge.publish()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.shed_ac_power") is None

    bridge.measurements = awake
    bridge.device["identity"] = identity
    bridge.publish()
    await refresh(hass, entry)
    assert hass.states.get("sensor.shed_ac_power").state == "0"
    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier(
        (DOMAIN, f"{BRIDGE_ID}_{INVERTER}"), entry.entry_id
    )
    hub = registry.async_get_device_by_identifier((DOMAIN, BRIDGE_ID), entry.entry_id)
    assert (device.model, device.serial_number) == ("X1", "123")
    assert device.via_device_id == hub.id


async def test_other_bridge_on_this_address(hass, bridge, loaded):
    bridge.status["bridge"]["id"] = "heliograph-ffffff"
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "unavailable"


async def test_removed_inverter_can_be_deleted(hass, bridge, loaded):
    registry = dr.async_get(hass)
    device = registry.async_get_device_by_identifier(
        (DOMAIN, f"{BRIDGE_ID}_{INVERTER}"), loaded.entry_id
    )
    assert not await async_remove_config_entry_device(hass, loaded, device)

    bridge.status["devices"] = []
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "unavailable"
    assert await async_remove_config_entry_device(hass, loaded, device)


async def test_unreachable_then_unload(hass, bridge, entry, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get("http://192.0.2.10/api/v1/status", exc=TimeoutError())
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    bridge.publish()
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)

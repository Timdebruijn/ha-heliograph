import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr

from custom_components.heliograph import async_remove_config_entry_device
from custom_components.heliograph.const import DOMAIN

from .conftest import BASE, INVERTER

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


def device_of(hass, entry, inverter_id=INVERTER):
    return dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, f"{BRIDGE_ID}_{inverter_id}"), entry.entry_id
    )


async def test_deleted_inverter_can_return(hass, bridge, loaded):
    device = device_of(hass, loaded)
    assert not await async_remove_config_entry_device(hass, loaded, device)

    rows = bridge.status["devices"]
    bridge.status["devices"] = []
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "unavailable"
    assert await async_remove_config_entry_device(hass, loaded, device)
    dr.async_get(hass).async_remove_device(device.id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.shed_ac_power") is None

    bridge.status["devices"] = rows
    bridge.publish()
    await refresh(hass, loaded)
    assert hass.states.get("sensor.shed_ac_power").state == "0"


async def test_delete_while_bridge_is_unreachable(hass, bridge, loaded, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/status", exc=TimeoutError())
    await hass.config_entries.async_reload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.SETUP_RETRY
    assert await async_remove_config_entry_device(hass, loaded, device_of(hass, loaded))


async def test_name_survives_a_restart_at_night(hass, bridge, entry):
    del bridge.device["label"]
    bridge.publish()
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert device_of(hass, entry).name == "X1"

    bridge.device["identity"] = {"manufacturer": "Acme"}
    bridge.publish()
    await refresh(hass, entry)
    assert device_of(hass, entry).name == "X1"


async def test_name_before_the_model_is_known(hass, bridge, entry):
    del bridge.device["label"]
    bridge.device["identity"] = {"manufacturer": "Acme"}
    bridge.publish()
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert device_of(hass, entry).name == "Acme"


@pytest.mark.parametrize(
    ("identity", "name"), [({"model": "X1"}, "X1"), ({"manufacturer": "Acme"}, "Acme")]
)
async def test_identical_inverters_have_different_names(hass, bridge, entry, identity, name):
    del bridge.device["label"]
    bridge.device["identity"] = identity
    bridge.status["devices"].append({"id": "modbus_profile-2", "online": True})
    bridge.publish()
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert device_of(hass, entry).name == name
    assert device_of(hass, entry, "modbus_profile-2").name == f"{name} #2"


async def test_names_stay_when_the_first_inverter_fails_to_start(hass, bridge, entry):
    del bridge.device["label"]
    bridge.status["bridge"] |= {"devices_configured": 2, "devices_started": 2}
    bridge.status["devices"].append({"id": "modbus_profile-2", "online": True})
    bridge.publish()
    assert await hass.config_entries.async_setup(entry.entry_id)

    bridge.status["bridge"]["devices_started"] = 1
    del bridge.status["devices"][0]
    bridge.publish()
    await refresh(hass, entry)
    assert device_of(hass, entry, "modbus_profile-2").name == "X1 #2"


async def test_unreachable_then_unload(hass, bridge, entry, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get("http://192.0.2.10/api/v1/status", exc=TimeoutError())
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    bridge.publish()
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)

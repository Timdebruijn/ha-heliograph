"""A bridge with one inverter, as the REST API of firmware 0.41.4 describes it."""

import copy

import pytest
from homeassistant.const import CONF_HOST
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.heliograph.const import DOMAIN

HOST = "192.0.2.10"
BASE = f"http://{HOST}/api/v1"
INVERTER = "modbus_profile-1"


def reading(name, value, unit):
    return {"display_name": name, "value": value, "unit": unit, "valid": True, "stale": False}


STATUS = {
    "bridge": {
        "id": "heliograph-a1b2c3",
        "name": "Heliograph",
        "firmware_version": "0.41.4",
        "board_id": "rs485-can",
    },
    "devices": [{"id": INVERTER, "online": True}],
}
DEVICE = {
    "id": INVERTER,
    "label": "Shed",
    "identity": {"manufacturer": "Acme", "model": "X1", "serial_number": "123"},
}
MEASUREMENTS = {
    "ac.power.total": reading("AC Power", 0, "W"),
    "energy.total": reading("Energy Total", 36711.4, "kWh"),
    "battery.soc": reading("Battery SoC", 55, "%"),
    "control.active_power_limit": reading("Power Limit", 100, "%"),
    "new.channel": reading("New Channel", 7, "W"),
    "inverter.fault": reading("Fault", 0, ""),
}


class Bridge:
    """The mocked bridge. Change the documents, then call publish()."""

    def __init__(self, mocker):
        self._mocker = mocker
        self.status = copy.deepcopy(STATUS)
        self.device = copy.deepcopy(DEVICE)
        self.measurements = copy.deepcopy(MEASUREMENTS)

    def publish(self):
        self._mocker.clear_requests()
        self._mocker.get(f"{BASE}/status", json=self.status)
        for row in self.status["devices"]:
            path = f"{BASE}/devices/{row['id']}"
            self._mocker.get(path, json=self.device | {"id": row["id"]})
            self._mocker.get(f"{path}/measurements", json={"measurements": self.measurements})


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from this repository."""


@pytest.fixture
def bridge(aioclient_mock):
    bridge = Bridge(aioclient_mock)
    bridge.publish()
    return bridge


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=STATUS["bridge"]["id"], data={CONF_HOST: HOST})
    entry.add_to_hass(hass)
    return entry

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST

from custom_components.heliograph.const import DOMAIN

from .conftest import BASE, HOST, INVERTER


async def submit(hass, host):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    return await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_HOST: host})


@pytest.mark.parametrize("typed", [HOST, f" http://{HOST}/#settings "])
async def test_creates_entry(hass, bridge, typed):
    result = await submit(hass, typed)
    assert result["type"] == "create_entry"
    assert result["data"] == {CONF_HOST: HOST}
    assert result["result"].unique_id == "heliograph-a1b2c3"


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ({"exc": aiohttp.ClientConnectionError()}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"text": "<html>"}, "not_heliograph"),
        ({"json": {"hello": 1}}, "not_heliograph"),
    ],
)
async def test_errors_then_recovers(hass, bridge, aioclient_mock, response, error):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/status", **response)
    result = await submit(hass, HOST)
    assert result["errors"] == {"base": error}

    bridge.publish()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] == "create_entry"


async def test_invalid_host(hass):
    assert (await submit(hass, "http://"))["errors"] == {CONF_HOST: "invalid_host"}


@pytest.mark.parametrize(
    ("typed", "host"),
    [
        ("fd00::2", "[fd00::2]"),
        ("http://[fd00::2]/", "[fd00::2]"),
        ("heliograph.local:8080", "heliograph.local:8080"),
    ],
)
async def test_ipv6_and_port(hass, bridge, aioclient_mock, typed, host):
    aioclient_mock.get(f"http://{host}/api/v1/status", json=bridge.status)
    aioclient_mock.get(f"http://{host}/api/v1/devices/{INVERTER}", json=bridge.device)
    aioclient_mock.get(
        f"http://{host}/api/v1/devices/{INVERTER}/measurements", json={"measurements": {}}
    )
    assert (await submit(hass, typed))["data"] == {CONF_HOST: host}


async def test_same_bridge_twice(hass, bridge, entry):
    assert (await submit(hass, HOST))["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("bridge_id", "reason", "host"),
    [
        ("heliograph-a1b2c3", "reconfigure_successful", HOST),
        ("heliograph-ffffff", "wrong_bridge", "192.0.2.99"),
    ],
)
async def test_reconfigure(hass, bridge, entry, bridge_id, reason, host):
    hass.config_entries.async_update_entry(entry, data={CONF_HOST: "192.0.2.99"})
    bridge.status["bridge"]["id"] = bridge_id
    bridge.publish()
    flow = await entry.start_reconfigure_flow(hass)
    assert flow["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {CONF_HOST: HOST})
    await hass.async_block_till_done()
    assert result["reason"] == reason
    assert entry.data[CONF_HOST] == host

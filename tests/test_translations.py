import json
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.heliograph.const import FLAG_MEASUREMENTS, NAMED_MEASUREMENTS

TRANSLATIONS = Path(__file__).parent.parent / "custom_components/heliograph/translations"


@pytest.mark.parametrize("language", ["en", "nl"])
def test_every_named_measurement_has_a_name(language):
    entity = json.loads((TRANSLATIONS / f"{language}.json").read_text())["entity"]

    def keys(ids):
        return {measurement_id.replace(".", "_") for measurement_id in ids}

    assert set(entity["sensor"]) == keys(NAMED_MEASUREMENTS - FLAG_MEASUREMENTS)
    assert set(entity["binary_sensor"]) == keys(FLAG_MEASUREMENTS) | {"online"}
    for platform in entity.values():
        names = [entry["name"] for entry in platform.values()]
        assert len(names) == len(set(names))


@pytest.mark.parametrize(
    ("language", "power", "fault"),
    [("en", "Shed AC power", "Shed Fault"), ("nl", "Shed AC-vermogen", "Shed Storing")],
)
async def test_names_follow_the_language(hass, bridge, entry, language, power, fault):
    hass.config.language = language
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    names = {
        registered.unique_id.removeprefix("heliograph-a1b2c3_modbus_profile-1_"): hass.states.get(
            registered.entity_id
        ).name
        for registered in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    assert names["ac.power.total"] == power
    assert names["inverter.fault"] == fault
    # Not known to this version: the name comes from the bridge.
    assert names["new.channel"] == "Shed New Channel"

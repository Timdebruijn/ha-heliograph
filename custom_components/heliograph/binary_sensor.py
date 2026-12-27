"""Whether an inverter answers, and its yes/no measurements."""

from functools import partial

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Inverter
from .const import FLAG_MEASUREMENTS
from .coordinator import HeliographConfigEntry, HeliographCoordinator
from .entity import HeliographEntity, HeliographMeasurementEntity, async_add_new_entities

PARALLEL_UPDATES = 0

DEVICE_CLASSES = {
    "grid.connected": BinarySensorDeviceClass.CONNECTIVITY,
    "inverter.fault": BinarySensorDeviceClass.PROBLEM,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeliographConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data

    def build(inverter: Inverter):
        flags = {
            key: partial(HeliographFlag, coordinator, inverter.id, key)
            for key in inverter.measurements
            if key in FLAG_MEASUREMENTS
        }
        return {"online": partial(HeliographOnline, coordinator, inverter.id), **flags}

    async_add_new_entities(entry, async_add_entities, build)


class HeliographOnline(HeliographEntity, BinarySensorEntity):
    """Whether the inverter answers the bridge. Normally off at night."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "online"

    def __init__(self, coordinator: HeliographCoordinator, inverter_id: str) -> None:
        super().__init__(coordinator, inverter_id, "online")

    @property
    def is_on(self) -> bool:
        """Return whether the inverter answers."""
        return self.inverter.online


class HeliographFlag(HeliographMeasurementEntity, BinarySensorEntity):
    """One yes/no measurement."""

    def __init__(
        self, coordinator: HeliographCoordinator, inverter_id: str, measurement_id: str
    ) -> None:
        super().__init__(coordinator, inverter_id, measurement_id)
        self._attr_device_class = DEVICE_CLASSES.get(measurement_id)

    @property
    def is_on(self) -> bool | None:
        """Return the flag, or None while it is unknown."""
        return None if self.value is None else bool(self.value)

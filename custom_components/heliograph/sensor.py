"""Numeric measurements of the inverters."""

from functools import partial

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Inverter
from .const import FLAG_MEASUREMENTS
from .coordinator import HeliographConfigEntry, HeliographCoordinator
from .entity import HeliographMeasurementEntity, async_add_new_entities

PARALLEL_UPDATES = 0

# unit -> device class, state class, decimals. The same mapping as the MQTT discovery in the
# firmware; the unit identifies the quantity, because the REST API does not name its type.
UNITS = {
    "W": (SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT, 0),
    "V": (SensorDeviceClass.VOLTAGE, SensorStateClass.MEASUREMENT, 0),
    "A": (SensorDeviceClass.CURRENT, SensorStateClass.MEASUREMENT, 2),
    "Hz": (SensorDeviceClass.FREQUENCY, SensorStateClass.MEASUREMENT, 0),
    "°C": (SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, 1),
    "kWh": (SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 2),
    "h": (SensorDeviceClass.DURATION, SensorStateClass.TOTAL_INCREASING, 0),
    "%": (None, SensorStateClass.MEASUREMENT, 0),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeliographConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""

    def build(inverter: Inverter):
        return {
            key: partial(HeliographSensor, entry.runtime_data, inverter.id, key)
            for key in inverter.measurements
            if key not in FLAG_MEASUREMENTS
        }

    async_add_new_entities(entry, async_add_entities, build)


class HeliographSensor(HeliographMeasurementEntity, SensorEntity):
    """One numeric measurement."""

    def __init__(
        self, coordinator: HeliographCoordinator, inverter_id: str, measurement_id: str
    ) -> None:
        super().__init__(coordinator, inverter_id, measurement_id)
        unit = coordinator.data.inverters[inverter_id].measurements[measurement_id].get("unit")
        self._attr_native_unit_of_measurement = unit or None
        if unit in UNITS:
            (
                self._attr_device_class,
                self._attr_state_class,
                self._attr_suggested_display_precision,
            ) = UNITS[unit]
        # Not every percentage is a state of charge: a power limit is one too.
        if unit == "%" and measurement_id.startswith("battery."):
            self._attr_device_class = SensorDeviceClass.BATTERY

    @property
    def native_value(self) -> float | None:
        """Return the current reading."""
        return self.value

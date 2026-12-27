"""Shared parts of the Heliograph entities."""

from collections.abc import Callable
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Inverter
from .const import NAMED_MEASUREMENTS
from .coordinator import HeliographConfigEntry, HeliographCoordinator


class HeliographEntity(CoordinatorEntity[HeliographCoordinator]):
    """An entity that belongs to one inverter."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HeliographCoordinator, inverter_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._inverter_id = inverter_id
        identifier = coordinator.device_identifier(inverter_id)
        self._attr_unique_id = f"{identifier[1]}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={identifier})

    @property
    def inverter(self) -> Inverter | None:
        """Return the inverter, or None when the bridge no longer has it."""
        return self.coordinator.data.inverters.get(self._inverter_id)

    @property
    def available(self) -> bool:
        """Return whether the bridge answers and still has this inverter."""
        return super().available and self.inverter is not None


class HeliographMeasurementEntity(HeliographEntity):
    """An entity that shows one measurement."""

    def __init__(
        self, coordinator: HeliographCoordinator, inverter_id: str, measurement_id: str
    ) -> None:
        super().__init__(coordinator, inverter_id, measurement_id)
        self._measurement_id = measurement_id
        if measurement_id in NAMED_MEASUREMENTS:
            self._attr_translation_key = measurement_id.replace(".", "_")
        else:
            measurement = coordinator.data.inverters[inverter_id].measurements[measurement_id]
            self._attr_name = measurement.get("display_name") or measurement_id

    @property
    def available(self) -> bool:
        """Return whether the inverter itself answers."""
        return super().available and self.inverter.online

    @property
    def value(self) -> Any:
        """Return the current reading. None means unknown, which is never zero."""
        return self.inverter.measurements.get(self._measurement_id, {}).get("value")


@callback
def async_add_new_entities(
    entry: HeliographConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    build: Callable[[Inverter], dict[str, Callable[[], Entity]]],
) -> None:
    """Add entities now and whenever the bridge reports something new.

    A bridge that boots at night has no measurements until its inverter wakes up.
    """
    coordinator = entry.runtime_data
    seen: set[tuple[str, str]] = set()

    @callback
    def add_new() -> None:
        new = []
        for inverter in coordinator.data.inverters.values():
            for key, factory in build(inverter).items():
                if (inverter.id, key) not in seen:
                    seen.add((inverter.id, key))
                    new.append(factory())
        if new:
            async_add_entities(new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


NUMBER_CONFIG = [
    ("dhw_setpoint", "Temperatura zadana CWU", 4, 20, 75, 1, "°C"),
    ("room_air_setpoint", "Temperatura zadana pomieszczenia", 3, 17, 30, 0.5, "°C"),
    ("t1s_zone2", "Temperatura zadana CO – strefa 2", 12, 5, 70, 1, "°C"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        YorkYKFNumber(coordinator, entry, *config)
        for config in NUMBER_CONFIG
    )


class YorkYKFNumber(CoordinatorEntity, NumberEntity):
    def __init__(self, coordinator, entry, key, name, address, minimum, maximum, step, unit):
        super().__init__(coordinator)
        self._key = key
        self._address = address
        self._step = step
        self._attr_unique_id = f"{entry.entry_id}_{key}_control"
        self._attr_name = name
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        self._attr_mode = NumberMode.BOX
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)

    async def async_set_native_value(self, value: float) -> None:
        if self._address == 3:
            # Sterownik przechowuje temperaturę pokojową jako wartość * 2.
            raw = int(round(float(value) * 2))
        else:
            raw = int(round(float(value)))
        await self.coordinator.async_write_register(self._address, raw)

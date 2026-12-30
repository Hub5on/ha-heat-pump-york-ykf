import math
from homeassistant.exceptions import HomeAssistantError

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
    def available(self):
        if not self.coordinator.ready or (self._address == 4 and not self.coordinator.dhw_control_enabled):
            return False
        data = self.coordinator.data or {}
        if self._address == 3 and not data.get("config_210", 0) & (1 << 4):
            return False
        if self._address == 4 and not data.get("config_210", 0) & (1 << 15):
            return False
        if self._address == 12 and not data.get("config_211", 0) & (1 << 3):
            return False
        return super().available and self.coordinator.controls_enabled

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)

    @property
    def native_min_value(self):
        return self.coordinator.displayed_bounds(self._address, (self._attr_native_min_value, self._attr_native_max_value))[0]

    @property
    def native_max_value(self):
        return self.coordinator.displayed_bounds(self._address, (self._attr_native_min_value, self._attr_native_max_value))[1]

    async def async_set_native_value(self, value: float) -> None:
        raw = float(value) * (2 if self._address == 3 else 1)
        if not math.isfinite(raw) or not raw.is_integer():
            raise HomeAssistantError("Invalid temperature step")
        await self.coordinator.async_write_register(self._address, int(raw))

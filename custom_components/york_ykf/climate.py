from homeassistant.components.climate import (
    ClimateEntity, HVACMode, HVACAction,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


MODE_MAP = {
    0: HVACMode.OFF,
    2: HVACMode.COOL,
    3: HVACMode.HEAT,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([YorkYKFClimate(coordinator, entry)])


class YorkYKFClimate(CoordinatorEntity, ClimateEntity):
    """Odczytowa encja klimatu; zapis sterowania pozostawiony wyłączony do walidacji."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.COOL, HVACMode.HEAT]

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_name = "Pompa ciepła"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def current_temperature(self):
        return self.coordinator.data.get("water_out_temp")

    @property
    def target_temperature(self):
        return self.coordinator.data.get("t1s_zone1")

    @property
    def hvac_mode(self):
        mode = self.coordinator.data.get("unit_mode")
        return MODE_MAP.get(mode, HVACMode.OFF)

    @property
    def hvac_action(self):
        data = self.coordinator.data
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if data.get("output_bits", 0) & (1 << 13):
            return HVACAction.HEATING if self.hvac_mode == HVACMode.HEAT else HVACAction.COOLING
        return HVACAction.IDLE

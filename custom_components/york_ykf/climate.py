import logging

from homeassistant.components.climate import (
    ClimateEntity, HVACMode, HVACAction, ClimateEntityFeature,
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
    1: HVACMode.AUTO,
    2: HVACMode.COOL,
    3: HVACMode.HEAT,
}
MODE_TO_REGISTER = {
    HVACMode.AUTO: 1,
    HVACMode.COOL: 2,
    HVACMode.HEAT: 3,
}

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        YorkYKFClimate(coordinator, entry),
        YorkYKFDHWClimate(coordinator, entry),
    ])


class YorkYKFClimate(CoordinatorEntity, ClimateEntity):
    """Sterowanie obiegiem CO strefy 1 przez rejestry sterownika."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.AUTO, HVACMode.COOL, HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_min_temp = 5
    _attr_max_temp = 70
    _attr_target_temperature_step = 1

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_name = "Pompa ciepła – CO"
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
        flags = self.coordinator.data.get("plc_power_flags", 0)
        if not (flags & (1 << 1)):
            return HVACMode.OFF
        return MODE_MAP.get(self.coordinator.data.get("unit_mode"), HVACMode.OFF)

    @property
    def hvac_action(self):
        mode = self.hvac_mode
        if mode == HVACMode.OFF:
            return HVACAction.OFF
        if not self.coordinator.data.get("compressor_running"):
            return HVACAction.IDLE
        if mode == HVACMode.COOL:
            return HVACAction.COOLING
        return HVACAction.HEATING

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.coordinator.async_write_bit(0, 1, False)
            return

        register_mode = MODE_TO_REGISTER.get(hvac_mode)
        if register_mode is None:
            return

        # Najpierw tryb pracy, następnie zezwolenie na CO w strefie 1.
        if await self.coordinator.async_write_register(1, register_mode):
            await self.coordinator.async_write_bit(0, 1, True)

    async def async_set_temperature(self, **kwargs) -> None:
        temperature = kwargs.get("temperature")
        if temperature is None:
            return
        value = int(round(float(temperature)))
        value = max(5, min(70, value))
        await self.coordinator.async_write_register(11, value)

class YorkYKFDHWClimate(CoordinatorEntity, ClimateEntity):
    """Podgląd i nastawa temperatury CWU; przełączanie CWU pozostaje zablokowane."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_min_temp = 20
    _attr_max_temp = 75
    _attr_target_temperature_step = 1

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_climate_dhw"
        self._attr_name = "Pompa ciepła – CWU"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def current_temperature(self):
        return self.coordinator.data.get("dhw_temp_t5")

    @property
    def target_temperature(self):
        return self.coordinator.data.get("dhw_setpoint")

    @property
    def hvac_mode(self):
        # BIT2 jest na razie tylko odczytywany. Nie zakładamy, że jego
        # przypisanie do CWU jest potwierdzone dla każdej konfiguracji.
        flags = self.coordinator.data.get("plc_power_flags", 0)
        return HVACMode.HEAT if (flags & (1 << 2)) else HVACMode.OFF

    @property
    def hvac_action(self):
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if not self.coordinator.data.get("compressor_running"):
            return HVACAction.IDLE
        return HVACAction.HEATING

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        # Celowo nie zapisujemy BIT2, dopóki jego mapowanie nie zostanie
        # potwierdzone. Dzięki temu przełącznik termostatu nie steruje
        # przypadkowo drugą strefą CO.
        _LOGGER.warning(
            "Zmiana trybu CWU z Home Assistant jest zablokowana do czasu "
            "potwierdzenia mapowania BIT2 rejestru PLC 40001."
        )

    async def async_set_temperature(self, **kwargs) -> None:
        temperature = kwargs.get("temperature")
        if temperature is None:
            return
        value = int(round(float(temperature)))
        value = max(20, min(75, value))
        await self.coordinator.async_write_register(4, value)


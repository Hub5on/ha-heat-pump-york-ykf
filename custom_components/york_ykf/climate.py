from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
    HVACAction,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator

# Mapowanie trybów (może wymagać korekty po testach)
MODE_MAP = {
    0: HVACMode.OFF,
    1: HVACMode.HEAT,
    2: HVACMode.COOL,
    3: HVACMode.AUTO,
    4: HVACMode.HEAT_COOL,  # czasem DHW / Auto
}

REVERSE_MODE_MAP = {v: k for k, v in MODE_MAP.items()}

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([YorkYKFClimate(coordinator, entry)])

class YorkYKFClimate(CoordinatorEntity, ClimateEntity):
    """Encja Climate dla pompy York YKF."""

    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL, HVACMode.AUTO]

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_name = "Pompa ciepła"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF09CNC",
        }

    @property
    def current_temperature(self) -> float | None:
        # Najczęściej pokazujemy temperaturę wody wylotowej
        return self.coordinator.data.get("water_out_temp")

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.get("target_temp")

    @property
    def hvac_mode(self) -> HVACMode:
        power = self.coordinator.data.get("power")
        if power == 0:
            return HVACMode.OFF

        mode = self.coordinator.data.get("mode")
        return MODE_MAP.get(mode, HVACMode.OFF)

    @property
    def hvac_action(self) -> HVACAction | None:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if self.hvac_mode == HVACMode.HEAT:
            return HVACAction.HEATING
        if self.hvac_mode == HVACMode.COOL:
            return HVACAction.COOLING
        return HVACAction.IDLE

    async def async_set_temperature(self, **kwargs) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return

        # Temperatura zadana jest zwykle ×10
        value = int(temperature * 10)
        success = await self.coordinator.async_write_register(2, value)
        if success:
            await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.coordinator.async_write_register(0, 0)
        else:
            # Najpierw włączamy pompę
            await self.coordinator.async_write_register(0, 1)
            mode_value = REVERSE_MODE_MAP.get(hvac_mode)
            if mode_value is not None:
                await self.coordinator.async_write_register(1, mode_value)

        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
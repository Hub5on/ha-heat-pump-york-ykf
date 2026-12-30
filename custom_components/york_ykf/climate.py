import math
from homeassistant.exceptions import HomeAssistantError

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

def _whole_temperature(kwargs):
    value = kwargs.get("temperature")
    if value is None:
        raise HomeAssistantError("Temperature is required")
    value = float(value)
    if not math.isfinite(value) or not value.is_integer():
        raise HomeAssistantError("Temperature must be a whole number")
    return int(value)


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


PARALLEL_UPDATES = 0


class _YorkTarget(CoordinatorEntity, ClimateEntity):
    _address: int
    _target_key: str

    @property
    def extra_state_attributes(self):
        pending = self.coordinator.pending_targets.get(self._address)
        return {
            "pending_temperature": pending[1] if pending else None,
            "confirmed_temperature": self.coordinator.data.get(self._target_key),
        }

    @property
    def native_target_temperature(self):
        pending = self.coordinator.pending_targets.get(self._address)
        if pending and self.coordinator.entry.options.get("preview_target", False):
            return pending[1]
        return self.coordinator.data.get(self._target_key)


class YorkYKFClimate(_YorkTarget):
    """Sterowanie obiegiem CO strefy 1 przez rejestry sterownika."""

    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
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
    def available(self):
        return self.coordinator.ready

    @property
    def native_current_temperature(self):
        return self.coordinator.data.get("water_out_temp")

    _address = 11
    _target_key = "t1s_zone1"

    @property
    def hvac_mode(self):
        flags = self.coordinator.data.get("plc_power_flags", 0)
        if not (flags & (1 << 1)):
            return HVACMode.OFF
        return MODE_MAP.get(self.coordinator.data.get("plc_mode_setting"))

    @property
    def hvac_action(self):
        mode = self.hvac_mode
        if mode == HVACMode.OFF:
            return HVACAction.OFF
        data = self.coordinator.data
        # The compressor may be running for DHW or defrost, not zone 1.
        if data.get("plc_power_flags", 0) & 0x000D or data.get("status_bits", 0) & 2:
            return None
        if data.get("compressor_running") is None:
            return None
        if not data["compressor_running"]:
            return None if data.get("output_bits", 0) & 0x4007 else HVACAction.IDLE
        return {2: HVACAction.COOLING, 3: HVACAction.HEATING}.get(data.get("unit_mode"))

    @property
    def min_temp(self):
        return self.coordinator.displayed_bounds(11, (5, 70))[0]

    @property
    def max_temp(self):
        return self.coordinator.displayed_bounds(11, (5, 70))[1]

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        value = 0 if hvac_mode == HVACMode.OFF else MODE_TO_REGISTER.get(hvac_mode)
        if value is None:
            raise HomeAssistantError("Unsupported CO mode")
        await self.coordinator.async_set_co_mode(value)

    async def async_set_temperature(self, **kwargs) -> None:
        if kwargs.get("hvac_mode") not in (None, self.hvac_mode):
            raise HomeAssistantError("Set the operating mode separately before setting temperature")
        await self.coordinator.async_request_target(11, _whole_temperature(kwargs))


class YorkYKFDHWClimate(_YorkTarget):
    """DHW setpoint and explicitly verified enable bit."""

    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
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
    def available(self):
        return self.coordinator.ready and bool(self.coordinator.data.get("config_210", 0) & (1 << 15))

    @property
    def native_current_temperature(self):
        return self.coordinator.data.get("dhw_temp_t5")

    _address = 4
    _target_key = "dhw_setpoint"

    @property
    def hvac_mode(self):
        if not self.coordinator.dhw_bit_confirmed:
            return None
        if not self.coordinator.data.get("config_210", 0) & (1 << 15):
            return HVACMode.OFF
        flags = self.coordinator.data.get("plc_power_flags", 0)
        return HVACMode.HEAT if (flags & (1 << 2)) else HVACMode.OFF

    @property
    def hvac_action(self):
        # No verified circuit-specific feedback.
        return HVACAction.OFF if self.hvac_mode == HVACMode.OFF else None

    @property
    def min_temp(self):
        return self.coordinator.displayed_bounds(4, (20, 75))[0]

    @property
    def max_temp(self):
        return self.coordinator.displayed_bounds(4, (20, 75))[1]

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode not in (HVACMode.OFF, HVACMode.HEAT):
            raise HomeAssistantError("Unsupported DHW mode")
        await self.coordinator.async_write_bit(0, 2, hvac_mode == HVACMode.HEAT)

    async def async_set_temperature(self, **kwargs) -> None:
        if kwargs.get("hvac_mode") not in (None, self.hvac_mode):
            raise HomeAssistantError("Set DHW mode separately")
        await self.coordinator.async_request_target(4, _whole_temperature(kwargs))


# Compatibility with HA versions before 2026.11. Do not register deprecated
# overrides on newer versions, where the base class handles unit conversion.
if not hasattr(ClimateEntity, "native_current_temperature"):
    for entity_class in (YorkYKFClimate, YorkYKFDHWClimate):
        entity_class._attr_temperature_unit = UnitOfTemperature.CELSIUS
        entity_class.current_temperature = entity_class.native_current_temperature
        entity_class.target_temperature = entity_class.native_target_temperature

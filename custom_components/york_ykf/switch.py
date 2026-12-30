from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


# Sterowanie bitami rejestru 0 (PLC:40001).
# BIT0: strefa 1 – regulacja pokojowa; BIT1: strefa 1 – regulacja wodna.
# BIT2 requires explicit verification in integration options.
POWER_SWITCHES = [
    (0, "Zasilanie strefy 1 – regulacja pokojowa", "zone1_room"),
    (1, "Zasilanie CO – strefa 1", "zone1_water"),
    (2, "Zasilanie CWU", "dhw"),
]

# Rejestr 5 (PLC:40006): funkcje sterownika.
FUNCTION_SWITCHES = [
    (12, "Krzywa klimatyczna – strefa 1", "climate_curve_zone1"),
    (13, "Krzywa klimatyczna – strefa 2", "climate_curve_zone2"),
    (11, "Stała temperatura wody recyrkulacji", "constant_water_recirculation"),
    (10, "Tryb ECO", "eco_mode"),
    (6, "Tryb cichy", "quiet_mode"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        YorkYKFSwitch(coordinator, entry, 0, bit, name, key)
        for bit, name, key in POWER_SWITCHES
    ]
    entities.extend(
        YorkYKFSwitch(coordinator, entry, 5, bit, name, key)
        for bit, name, key in FUNCTION_SWITCHES
    )
    async_add_entities(entities)


class YorkYKFSwitch(CoordinatorEntity, SwitchEntity):
    """Przełącznik sterownika z zapisem bitu bez naruszania pozostałych ustawień."""

    def __init__(self, coordinator: YorkYKFCoordinator, entry, address, bit, name, key):
        super().__init__(coordinator)
        self._address = address
        self._bit = bit
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def available(self):
        if not self.coordinator.ready or not self.coordinator.controls_enabled:
            return False
        data = self.coordinator.data
        required = {(0, 0): ("config_210", 4), (5, 11): ("config_210", 12),
                    (5, 13): ("config_211", 3)}
        if capability := required.get((self._address, self._bit)):
            key, bit = capability
            return bool(data[key] & (1 << bit))
        if self._address == 0 and self._bit == 2:
            return super().available and self.coordinator.dhw_control_enabled and bool(self.coordinator.data.get("config_210", 0) & (1 << 15))
        return super().available and self.coordinator.controls_enabled

    @property
    def is_on(self):
        data_key = "plc_power_flags" if self._address == 0 else "function_settings"
        value = self.coordinator.data.get(data_key)
        return bool(value is not None and (value & (1 << self._bit)))

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_write_bit(self._address, self._bit, True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_write_bit(self._address, self._bit, False)

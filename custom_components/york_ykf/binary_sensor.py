from homeassistant.components.binary_sensor import (
    BinarySensorEntity, BinarySensorDeviceClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


# Rejestr 128 – statusy urządzenia. Numeracja bitów zgodna z tabelą producenta.
STATUS_BITS = [
    (1, "Odszranianie", "cold"),
    (2, "Zabezpieczenie przeciwzamrożeniowe", None),
    (3, "Powrót oleju", None),
    (4, "Zdalne włączanie/wyłączanie", None),
    (5, "Tryb testowy jednostki zewnętrznej", None),
    (6, "Termostat żąda grzania", None),
    (7, "Termostat żąda chłodzenia", None),
    (8, "Wejście energii słonecznej", None),
    (9, "Ochrona przeciwzamrożeniowa zasobnika CWU", None),
    (10, "Sygnał SG – wysoka cena energii", None),
    (11, "Sygnał EUV – darmowa energia", None),
]

# Rejestr 129 – wyjścia sterownika, nie potwierdzenie fizycznej pracy urządzeń.
OUTPUT_BITS = [
    (0, "Wyjście grzałki IBH1", None),
    (1, "Wyjście grzałki IBH2", None),
    (2, "Wyjście grzałki zasobnika TBH", None),
    (3, "Wyjście pompy PUMP_I", None),
    (4, "Wyjście zaworu SV1", None),
    (5, "Wyjście zaworu SV2", None),
    (6, "Wyjście pompy P_o", None),
    (7, "Wyjście pompy P_d", None),
    (8, "Wyjście pompy mieszającej P_c", None),
    (9, "Wyjście zaworu SV3", None),
    (10, "Wyjście HEAT 4", None),
    (11, "Wyjście pompy solarnej", None),
    (12, "Wyjście alarmu jednostki", "problem"),
    (13, "Sygnał RUN sprężarki", None),
    (14, "Wyjście dodatkowego źródła ciepła", None),
    (15, "Wyjście DEFROST", "cold"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        YorkYKFBitSensor(
            coordinator, entry, "status_bits", bit, f"Status: {name}", device_class
        )
        for bit, name, device_class in STATUS_BITS
    ]
    entities.extend(
        YorkYKFBitSensor(
            coordinator, entry, "output_bits", bit, name, device_class
        )
        for bit, name, device_class in OUTPUT_BITS
    )
    entities.extend(
        YorkYKFBitSensor(coordinator, entry, "function_settings", bit, name, None)
        for bit, name in ((6, "Status: Tryb cichy"), (10, "Status: Tryb ECO"))
    )
    entities.append(YorkYKFCompressorRunningSensor(coordinator, entry))
    entities.append(YorkYKFConnectionSensor(coordinator, entry))
    async_add_entities(entities)


class YorkYKFBitSensor(CoordinatorEntity, BinarySensorEntity):
    """Pojedynczy bit z rejestru statusu lub wyjść."""

    def __init__(self, coordinator, entry, key, bit, name, device_class):
        super().__init__(coordinator)
        self._key = key
        self._bit = bit
        self._attr_unique_id = f"{entry.entry_id}_{key}_bit_{bit}"
        self._attr_name = name
        self._attr_device_class = (
            getattr(BinarySensorDeviceClass, device_class.upper(), None)
            if device_class else None
        )
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def available(self):
        block = "plc" if self._key == "function_settings" else "unit"
        return self.coordinator.block_available(block)

    @property
    def is_on(self):
        value = self.coordinator.data.get(self._key)
        return None if value is None else bool(value & (1 << self._bit))


class YorkYKFCompressorRunningSensor(CoordinatorEntity, BinarySensorEntity):
    """Rzeczywista praca sprężarki wyznaczona z częstotliwości > 0 Hz."""

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_compressor_running_frequency"
        self._attr_name = "Sprężarka pracuje (częstotliwość)"
        self._attr_device_class = BinarySensorDeviceClass.RUNNING
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }

    @property
    def available(self):
        return self.coordinator.block_available("unit")

    @property
    def is_on(self):
        return self.coordinator.data.get("compressor_running")


class YorkYKFConnectionSensor(YorkYKFCompressorRunningSensor):
    """Last successful coordinator refresh, not a TCP socket heartbeat."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_communication_connected"
        self._attr_name = "Komunikacja Modbus"
        self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def available(self):
        return True

    @property
    def is_on(self):
        return self.coordinator.ready

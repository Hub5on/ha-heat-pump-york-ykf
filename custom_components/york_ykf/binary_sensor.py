from homeassistant.components.binary_sensor import (
    BinarySensorEntity, BinarySensorDeviceClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


# Rejestr 128: statusy. Rejestr 129: wyjścia obciążenia.
STATUS_BITS = [
    (1, "Odszranianie", "cold"),
    (2, "Zabezpieczenie przeciwzamrożeniowe", None),
    (3, "Powrót oleju", None),
    (4, "Zdalne włączanie/wyłączanie", None),
    (6, "Termostat żąda grzania", None),
    (7, "Termostat żąda chłodzenia", None),
    (8, "Wejście energii słonecznej", None),
    (9, "Ochrona przeciwzamrożeniowa zasobnika CWU", None),
]
OUTPUT_BITS = [
    (0, "Grzałka IBH1", None),
    (1, "Grzałka IBH2", None),
    (2, "Grzałka zasobnika TBH", None),
    (3, "Pompa wody PUMP_I", "running"),
    (4, "Zawór SV1", None),
    (5, "Zawór SV2", None),
    (6, "Zewnętrzna pompa wody P_o", "running"),
    (7, "Pompa powrotu P_d", "running"),
    (8, "Pompa mieszająca P_c", "running"),
    (9, "Zawór SV3", None),
    (10, "HEAT 4", None),
    (11, "Pompa solarna", "running"),
    (12, "Alarm jednostki", "problem"),
    (13, "Sprężarka pracuje", "running"),
    (14, "Dodatkowe źródło ciepła", None),
    (15, "Odszranianie jednostki", "cold"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for bit, name, device_class in STATUS_BITS:
        entities.append(YorkYKFBitSensor(
            coordinator, entry, "status_bits", bit, f"Status: {name}", device_class
        ))
    for bit, name, device_class in OUTPUT_BITS:
        entities.append(YorkYKFBitSensor(
            coordinator, entry, "output_bits", bit, name, device_class
        ))
    async_add_entities(entities)


class YorkYKFBitSensor(CoordinatorEntity, BinarySensorEntity):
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
    def is_on(self):
        value = self.coordinator.data.get(self._key)
        return bool(value is not None and (value & (1 << self._bit)))

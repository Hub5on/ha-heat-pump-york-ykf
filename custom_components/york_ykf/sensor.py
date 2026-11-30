from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]

    sensors = [
        YorkYKFTemperatureSensor(coordinator, entry, "target_temp", "Temperatura zadana", "mdi:thermometer"),
        YorkYKFTemperatureSensor(coordinator, entry, "water_out_temp", "Temperatura wody wylot", "mdi:thermometer-water"),
        YorkYKFTemperatureSensor(coordinator, entry, "water_in_temp", "Temperatura wody wlot", "mdi:thermometer-water"),
        YorkYKFTemperatureSensor(coordinator, entry, "ambient_temp", "Temperatura zewnętrzna", "mdi:sun-thermometer"),
    ]
    async_add_entities(sensors)

class YorkYKFTemperatureSensor(CoordinatorEntity, SensorEntity):
    """Sensor temperatury."""

    def __init__(self, coordinator, entry, key, name, icon):
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF09CNC",
        }

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)
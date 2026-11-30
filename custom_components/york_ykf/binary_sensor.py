from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.config_entries import ConfigEntry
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
    async_add_entities([YorkYKFPowerBinarySensor(coordinator, entry)])

class YorkYKFPowerBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Binary sensor pokazujący czy pompa jest włączona."""

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_power"
        self._attr_name = "Status"
        self._attr_device_class = BinarySensorDeviceClass.POWER
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF09CNC",
        }

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.get("power") == 1
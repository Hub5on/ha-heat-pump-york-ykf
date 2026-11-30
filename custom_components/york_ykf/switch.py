from homeassistant.components.switch import SwitchEntity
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
    async_add_entities([YorkYKFPowerSwitch(coordinator, entry)])

class YorkYKFPowerSwitch(CoordinatorEntity, SwitchEntity):
    """Przełącznik włącz/wyłącz pompę."""

    def __init__(self, coordinator: YorkYKFCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_power_switch"
        self._attr_name = "Zasilanie"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF09CNC",
        }

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.get("power") == 1

    async def async_turn_on(self, **kwargs) -> None:
        success = await self.coordinator.async_write_register(0, 1)
        if success:
            await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        success = await self.coordinator.async_write_register(0, 0)
        if success:
            await self.coordinator.async_request_refresh()
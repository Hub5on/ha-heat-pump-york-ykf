from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


CURVE_OPTIONS = [str(value) for value in range(1, 10)]
FORCE_OPTIONS = ["Nie wymuszaj", "Wymuś włączenie", "Wymuś wyłączenie"]
QUIET_OPTIONS = ["Poziom 1", "Poziom 2"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        YorkYKFSelect(coordinator, entry, "curve_zone1", "Krzywa klimatyczna strefy 1"),
        YorkYKFSelect(coordinator, entry, "curve_zone2", "Krzywa klimatyczna strefy 2"),
        YorkYKFSelect(coordinator, entry, "quiet_level", "Poziom trybu cichego"),
        YorkYKFSelect(coordinator, entry, "force_water_heating", "Wymuszenie ogrzewania wody"),
        YorkYKFSelect(coordinator, entry, "force_tbh", "Wymuszenie grzałki TBH"),
        YorkYKFSelect(coordinator, entry, "force_ibh", "Wymuszenie grzałek IBH"),
    ])


class YorkYKFSelect(CoordinatorEntity, SelectEntity):
    def __init__(self, coordinator, entry, key, name):
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}_control"
        self._attr_name = name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }
        if key.startswith("curve_"):
            self._attr_options = CURVE_OPTIONS
        elif key == "quiet_level":
            self._attr_options = QUIET_OPTIONS
        else:
            self._attr_options = FORCE_OPTIONS

    @property
    def current_option(self):
        data = self.coordinator.data
        if self._key == "curve_zone1":
            value = data.get("climate_curve_zone1")
        elif self._key == "curve_zone2":
            value = data.get("climate_curve_zone2")
        elif self._key == "quiet_level":
            return "Poziom 2" if (data.get("function_settings", 0) & (1 << 7)) else "Poziom 1"
        elif self._key == "force_water_heating":
            value = data.get("forced_water_heating")
        elif self._key == "force_tbh":
            value = data.get("forced_tbh")
        else:
            value = data.get("forced_ibh1")
        if self._key.startswith("curve_"):
            return str(value) if value is not None and 1 <= value <= 9 else None
        return {
            0: FORCE_OPTIONS[0],
            1: FORCE_OPTIONS[1],
            2: FORCE_OPTIONS[2],
        }.get(value)

    async def async_select_option(self, option: str) -> None:
        if self._key.startswith("curve_"):
            curve = int(option)
            address = 6
            bit_offset = 0 if self._key == "curve_zone1" else 8
            async with self.coordinator._write_lock:
                await self.coordinator._ensure_connected()
                result = await self.coordinator.client.read_holding_registers(
                    address=address, count=1, device_id=self.coordinator.slave
                )
                if result.isError():
                    return
                current = result.registers[0]
                updated = (current & ~(0xFF << bit_offset)) | (curve << bit_offset)
            await self.coordinator.async_write_register(address, updated)
            return

        if self._key == "quiet_level":
            await self.coordinator.async_write_bit(5, 7, option == "Poziom 2")
            return

        value = FORCE_OPTIONS.index(option)
        address = {
            "force_water_heating": 7,
            "force_tbh": 8,
            "force_ibh": 9,
        }[self._key]
        await self.coordinator.async_write_register(address, value)

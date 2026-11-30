from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

from .const import DOMAIN, DEFAULT_SCAN_INTERVAL, CONF_HOST, CONF_PORT, CONF_SLAVE

_LOGGER = logging.getLogger(__name__)

class YorkYKFCoordinator(DataUpdateCoordinator):
    """Coordinator do komunikacji z pompą York YKF przez Modbus TCP."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.host = entry.data[CONF_HOST]
        self.port = entry.data.get(CONF_PORT, 8899)
        self.slave = entry.data.get(CONF_SLAVE, 1)

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

        self.client = AsyncModbusTcpClient(host=self.host, port=self.port)

    async def _async_update_data(self):
        """Pobierz dane z pompy."""
        try:
            if not self.client.connected:
                await self.client.connect()

            # Odczytujemy kilka rejestrów naraz (adresy 0-10 na początek)
            result = await self.client.read_holding_registers(
                address=0,
                count=20,
                device_id=self.slave
            )

            if result.isError():
                raise UpdateFailed(f"Błąd odczytu Modbus: {result}")

            registers = result.registers

            data = {
                "power": registers[0],                    # 0 = Off, 1 = On
                "mode": registers[1],                     # Tryb pracy
                "target_temp": registers[2] / 10,         # Temp. zadana
                "water_out_temp": registers[5] / 10 if len(registers) > 5 else None,
                "water_in_temp": registers[6] / 10 if len(registers) > 6 else None,
                "ambient_temp": registers[7] / 10 if len(registers) > 7 else None,
                "raw_registers": registers,               # do debugowania
            }

            return data

        except ModbusException as err:
            raise UpdateFailed(f"Błąd komunikacji Modbus: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Nieoczekiwany błąd: {err}") from err

    async def async_write_register(self, address: int, value: int) -> bool:
        """Zapisz wartość do rejestru."""
        try:
            if not self.client.connected:
                await self.client.connect()

            result = await self.client.write_register(
                address=address,
                value=value,
                device_id=self.slave
            )
            return not result.isError()
        except Exception as err:
            _LOGGER.error("Błąd zapisu do rejestru %s: %s", address, err)
            return False
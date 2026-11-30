from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

from .const import (
    DOMAIN, DEFAULT_SCAN_INTERVAL, CONF_HOST, CONF_PORT, CONF_SLAVE,
    PLC_READ_START, PLC_READ_COUNT, UNIT_READ_START, UNIT_READ_COUNT,
)

_LOGGER = logging.getLogger(__name__)


def _signed_register(value: int) -> int:
    """Interpretuj 16-bitowy rejestr jako liczbę ze znakiem."""
    return value - 0x10000 if value & 0x8000 else value


class YorkYKFCoordinator(DataUpdateCoordinator):
    """Komunikacja Modbus TCP z modułem hydraulicznym York YKF."""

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

    async def _read_registers(self, address: int, count: int) -> list[int]:
        """Odczytaj blok rejestrów funkcją 03."""
        result = await self.client.read_holding_registers(
            address=address,
            count=count,
            device_id=self.slave,
        )
        if result.isError():
            raise UpdateFailed(
                f"Błąd odczytu Modbus, adres {address}, liczba {count}: {result}"
            )
        if not hasattr(result, "registers") or len(result.registers) != count:
            raise UpdateFailed(
                f"Niepełna odpowiedź Modbus, adres {address}: "
                f"oczekiwano {count} rejestrów"
            )
        return list(result.registers)

    async def _async_update_data(self) -> dict:
        try:
            if not self.client.connected:
                if not await self.client.connect():
                    raise UpdateFailed(
                        f"Nie można połączyć się z {self.host}:{self.port}"
                    )

            # Rejestry 0–12: sterownik przewodowy (nastawy i bity stref).
            plc = await self._read_registers(PLC_READ_START, PLC_READ_COUNT)

            # Rejestry 100–146: parametry pracy jednostki. Tylko odczyt 03H.
            unit = await self._read_registers(UNIT_READ_START, UNIT_READ_COUNT)

            def reg(address: int) -> int:
                return unit[address - UNIT_READ_START]

            def temp(address: int) -> float:
                return float(_signed_register(reg(address)))

            # Rejestr 2 zawiera dwie nastawy w osobnych bajtach:
            # starszy bajt = strefa 2, młodszy bajt = strefa 1.
            target_zone1 = plc[11]
            target_zone2 = plc[12]

            data = {
                # Zachowane klucze poprzednich encji HA.
                "power": 1 if (plc[0] & 0x000F) else 0,
                "mode": reg(101),
                "target_temp": float(target_zone1),
                "water_in_temp": temp(104),
                "water_out_temp": temp(105),
                "ambient_temp": temp(107),

                # Rejestry sterownika przewodowego 0–12.
                "plc_power_flags": plc[0],
                "plc_mode_setting": plc[1],
                "plc_t1s_zone1_packed": plc[2] & 0x00FF,
                "plc_t1s_zone2_packed": (plc[2] >> 8) & 0x00FF,
                "room_air_setpoint_raw": plc[3],
                "dhw_setpoint": plc[4],
                "function_settings": plc[5],
                "climate_curve_zone1": plc[6] & 0x00FF,
                "climate_curve_zone2": (plc[6] >> 8) & 0x00FF,
                "forced_water_heating": plc[7],
                "forced_tbh": plc[8],
                "forced_ibh1": plc[9],
                "t1s_zone1": float(target_zone1),
                "t1s_zone2": float(target_zone2),

                # Rejestry parametrów jednostki 100–146.
                "compressor_frequency": reg(100),
                "unit_mode": reg(101),
                "fan_speed": reg(102),
                "pmv_opening": reg(103),
                "t3_condenser_temp": temp(106),
                "compressor_discharge_temp": temp(108),
                "compressor_return_air_temp": temp(109),
                "t1_water_out_temp": temp(110),
                "t1b_temp": temp(111),
                "t2_liquid_temp": temp(112),
                "t2b_gas_temp": temp(113),
                "room_temp_ta": temp(114),
                "dhw_temp_t5": temp(115),
                "high_pressure": reg(116),
                "low_pressure": reg(117),
                "outdoor_current": reg(118),
                "outdoor_voltage": reg(119),
                "buffer_temp_tbt1": temp(120),
                "buffer_temp_tbt2": temp(121),
                "compressor_runtime_hours": reg(122),
                "unit_capacity_code": reg(123),
                "current_error_code": reg(124),
                "error_code_1": reg(125),
                "error_code_2": reg(126),
                "error_code_3": reg(127),
                "status_bits": reg(128),
                "output_bits": reg(129),
                "hydraulic_software_version": reg(130),
                "wired_controller_version": reg(131),
                "target_frequency": reg(132),
                "dc_bus_current": reg(133),
                "dc_bus_voltage": reg(134) / 10.0,
                "tf_module_temp": temp(135),
                "calculated_t1s_zone1": temp(136),
                "calculated_t1s_zone2": temp(137),
                "water_flow": reg(138) / 100.0,
                "outdoor_current_limit_scheme": reg(139),
                "hydraulic_module_power": reg(140) / 100.0,
                "solar_temp": temp(141),
                "parallel_units_status": reg(142),
                "electric_energy_high": reg(143),
                "electric_energy_low": reg(144),
                "output_energy_high": reg(145),
                "output_energy_low": reg(146),

                # Połączone słowa 32-bitowe; jednostka licznika nie jest
                # określona jednoznacznie w tabeli producenta.
                "electric_energy_counter_raw": (reg(143) << 16) | reg(144),
                "output_energy_counter_raw": (reg(145) << 16) | reg(146),

                "raw_plc_registers": plc,
                "raw_unit_registers": unit,
            }

            _LOGGER.debug(
                "York YKF: PLC=%s, UNIT=%s",
                list(enumerate(plc, start=PLC_READ_START)),
                list(enumerate(unit, start=UNIT_READ_START)),
            )
            return data

        except UpdateFailed:
            raise
        except (ModbusException, OSError) as err:
            raise UpdateFailed(f"Błąd komunikacji Modbus: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Nieoczekiwany błąd York YKF: {err}") from err

    async def async_write_register(self, address: int, value: int) -> bool:
        """Zapis pojedynczego rejestru sterownika; blokuj rejestry telemetryczne."""
        if not 0 <= address <= 12:
            _LOGGER.error(
                "Odrzucono zapis do rejestru %s: poza zakresem sterownika 0–12",
                address,
            )
            return False
        try:
            if not self.client.connected and not await self.client.connect():
                return False
            result = await self.client.write_register(
                address=address,
                value=value,
                device_id=self.slave,
            )
            if result.isError():
                _LOGGER.error("Błąd zapisu rejestru %s: %s", address, result)
                return False
            return True
        except Exception as err:
            _LOGGER.error("Błąd zapisu do rejestru %s: %s", address, err)
            return False

    async def async_shutdown(self) -> None:
        """Zamknij połączenie Modbus."""
        if self.client.connected:
            self.client.close()

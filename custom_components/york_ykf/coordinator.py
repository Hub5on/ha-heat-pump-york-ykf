from datetime import timedelta
import asyncio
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
        self._write_lock = asyncio.Lock()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = AsyncModbusTcpClient(host=self.host, port=self.port)

    async def _ensure_connected(self) -> None:
        if not self.client.connected and not await self.client.connect():
            raise UpdateFailed(f"Nie można połączyć się z {self.host}:{self.port}")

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
                f"Niepełna odpowiedź Modbus, adres {address}: oczekiwano {count} rejestrów"
            )
        return list(result.registers)

    async def _async_update_data(self) -> dict:
        try:
            await self._ensure_connected()

            plc = await self._read_registers(PLC_READ_START, PLC_READ_COUNT)
            unit = await self._read_registers(UNIT_READ_START, UNIT_READ_COUNT)
            # Rejestry 210–211: możliwości i konfiguracja czujników.
            config = await self._read_registers(210, 2)

            def reg(address: int) -> int:
                return unit[address - UNIT_READ_START]

            def temp(address: int):
                raw = reg(address)
                # 0xFFFF jest prawidłową wartością -1°C w kodzie U2.
                # 0x00FF pozostaje znacznikiem braku czujnika dla tej mapy.
                if raw == 0x00FF:
                    return None
                return float(_signed_register(raw))

            cfg210, cfg211 = config
            tbt1_enabled = bool(cfg211 & (1 << 1))
            tbt2_enabled = bool(cfg211 & (1 << 12))
            solar_enabled = bool(cfg211 & (1 << 9))
            t1b_enabled = bool(cfg211 & (1 << 6))
            ta_supported = bool(cfg210 & (1 << 4))

            # Rejestr 2: nastawy T1S w dwóch bajtach.
            target_zone1 = plc[2] & 0x00FF
            target_zone2 = (plc[2] >> 8) & 0x00FF

            # Rejestry 11/12 są osobnymi nastawami stref 1/2.
            t1s_zone1 = plc[11]
            t1s_zone2 = plc[12]

            raw_tbt1 = temp(120)
            raw_tbt2 = temp(121)
            raw_solar = temp(141)
            raw_t1b = temp(111)
            raw_ta = temp(114)

            data = {
                "power": 1 if (plc[0] & 0x0007) else 0,
                "mode": reg(101),
                "target_temp": float(t1s_zone1),
                "water_in_temp": temp(104),
                "water_out_temp": temp(105),
                "ambient_temp": temp(107),

                # Rejestry sterownika przewodowego 0–12.
                "plc_power_flags": plc[0],
                "plc_mode_setting": plc[1],
                "plc_t1s_zone1_packed": target_zone1,
                "plc_t1s_zone2_packed": target_zone2,
                "room_air_setpoint_raw": plc[3],
                "room_air_setpoint": plc[3] / 2.0,
                "dhw_setpoint": float(plc[4]),
                "function_settings": plc[5],
                "climate_curve_zone1": plc[6] & 0x00FF,
                "climate_curve_zone2": (plc[6] >> 8) & 0x00FF,
                "forced_water_heating": plc[7],
                "forced_tbh": plc[8],
                "forced_ibh1": plc[9],
                "t1s_zone1": float(t1s_zone1),
                "t1s_zone2": float(t1s_zone2),

                # Parametry jednostki 100–146.
                "compressor_frequency": reg(100),
                "compressor_running": reg(100) > 0,
                "unit_mode": reg(101),
                "fan_speed": reg(102),
                "pmv_opening": reg(103),
                "t3_condenser_temp": temp(106),
                "compressor_discharge_temp": temp(108),
                "compressor_return_air_temp": temp(109),
                "t1_water_out_temp": temp(110),
                "t1b_temp": raw_t1b if t1b_enabled else None,
                "t2_liquid_temp": temp(112),
                "t2b_gas_temp": temp(113),
                "room_temp_ta": raw_ta if ta_supported else None,
                "dhw_temp_t5": temp(115),
                "high_pressure": reg(116),
                "low_pressure": reg(117),
                "outdoor_current": reg(118),
                "outdoor_voltage": reg(119),
                "buffer_temp_tbt1": raw_tbt1 if tbt1_enabled else None,
                "buffer_temp_tbt2": raw_tbt2 if tbt2_enabled else None,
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
                "solar_temp": raw_solar if solar_enabled else None,
                "parallel_units_status": reg(142),
                "electric_energy_high": reg(143),
                "electric_energy_low": reg(144),
                "output_energy_high": reg(145),
                "output_energy_low": reg(146),
                "electric_energy_counter_raw": (reg(143) << 16) | reg(144),
                "output_energy_counter_raw": (reg(145) << 16) | reg(146),

                # Konfiguracja czujników.
                "config_210": cfg210,
                "config_211": cfg211,
                "tbt1_enabled": tbt1_enabled,
                "tbt2_enabled": tbt2_enabled,
                "solar_enabled": solar_enabled,
                "t1b_enabled": t1b_enabled,
                "ta_supported": ta_supported,

                "raw_plc_registers": plc,
                "raw_unit_registers": unit,
            }

            _LOGGER.debug(
                "York YKF: PLC=%s UNIT=%s CONFIG210_211=%s",
                list(enumerate(plc, start=PLC_READ_START)),
                list(enumerate(unit, start=UNIT_READ_START)),
                list(enumerate(config, start=210)),
            )
            return data

        except UpdateFailed:
            raise
        except (ModbusException, OSError) as err:
            raise UpdateFailed(f"Błąd komunikacji Modbus: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Nieoczekiwany błąd York YKF: {err}") from err

    async def async_write_register(self, address: int, value: int) -> bool:
        """Zapis pojedynczego rejestru sterownika przewodowego 0–12."""
        if not 0 <= address <= 12:
            _LOGGER.error("Odrzucono zapis do niedozwolonego rejestru %s", address)
            return False
        if not 0 <= value <= 0xFFFF:
            _LOGGER.error("Odrzucono wartość poza zakresem 16-bitowym: %s", value)
            return False

        async with self._write_lock:
            try:
                await self._ensure_connected()
                result = await self.client.write_register(
                    address=address,
                    value=value,
                    device_id=self.slave,
                )
                if result.isError():
                    _LOGGER.error("Błąd zapisu rejestru %s: %s", address, result)
                    return False
            except Exception as err:
                _LOGGER.error("Błąd zapisu rejestru %s: %s", address, err)
                return False

        await self.async_request_refresh()
        return True

    async def async_write_bit(self, address: int, bit: int, enabled: bool) -> bool:
        """Bezpieczny zapis bitu z zachowaniem pozostałych bitów rejestru."""
        if not 0 <= address <= 12 or not 0 <= bit <= 15:
            _LOGGER.error("Odrzucono zapis bitu: rejestr=%s bit=%s", address, bit)
            return False

        async with self._write_lock:
            try:
                await self._ensure_connected()
                read_result = await self.client.read_holding_registers(
                    address=address,
                    count=1,
                    device_id=self.slave,
                )
                if read_result.isError() or not read_result.registers:
                    _LOGGER.error("Nie można odczytać rejestru %s przed zapisem", address)
                    return False

                current = read_result.registers[0]
                mask = 1 << bit
                updated = (current | mask) if enabled else (current & ~mask)

                write_result = await self.client.write_register(
                    address=address,
                    value=updated,
                    device_id=self.slave,
                )
                if write_result.isError():
                    _LOGGER.error("Błąd zapisu bitu %s rejestru %s", bit, address)
                    return False
            except Exception as err:
                _LOGGER.error(
                    "Błąd zmiany bitu %s rejestru %s: %s", bit, address, err
                )
                return False

        await self.async_request_refresh()
        return True

    async def async_write_byte(self, address: int, shift: int, value: int) -> bool:
        """Zmień jeden bajt rejestru PLC, zachowując drugi bajt."""
        if not 0 <= address <= 12 or shift not in (0, 8) or not 0 <= value <= 0xFF:
            _LOGGER.error("Odrzucono zapis bajtu: address=%s shift=%s value=%s", address, shift, value)
            return False

        async with self._write_lock:
            try:
                await self._ensure_connected()
                read_result = await self.client.read_holding_registers(
                    address=address, count=1, device_id=self.slave
                )
                if read_result.isError() or not read_result.registers:
                    _LOGGER.error("Nie można odczytać rejestru %s przed zapisem bajtu", address)
                    return False
                current = read_result.registers[0]
                mask = 0xFF << shift
                updated = (current & ~mask) | (value << shift)
                write_result = await self.client.write_register(
                    address=address, value=updated, device_id=self.slave
                )
                if write_result.isError():
                    _LOGGER.error("Błąd zapisu bajtu rejestru %s", address)
                    return False
            except Exception as err:
                _LOGGER.error("Błąd zapisu bajtu rejestru %s: %s", address, err)
                return False

        await self.async_request_refresh()
        return True

    async def async_shutdown(self) -> None:
        """Zamknij połączenie Modbus."""
        if self.client.connected:
            self.client.close()

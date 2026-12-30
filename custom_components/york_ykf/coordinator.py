from datetime import timedelta
import asyncio
import logging
from datetime import datetime, timezone
from math import gcd
from time import monotonic

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

from .const import (
    DOMAIN, poll_intervals, CONF_HOST, CONF_PORT, CONF_SLAVE,
    PLC_READ_START, PLC_READ_COUNT, UNIT_READ_START, UNIT_READ_COUNT,
)

_LOGGER = logging.getLogger(__name__)


def _signed_register(value: int) -> int:
    """Interpretuj 16-bitowy rejestr jako liczbę ze znakiem."""
    return value - 0x10000 if value & 0x8000 else value


def new_stats():
    """Counters cover one config entry session, including control readbacks."""
    return {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "last_command_ms": None, "last_target_ms": None, "coalesced_targets": 0,
        "requests_by_block": {}, "timeouts_by_block": {},
        "read_requests": 0, "read_attempts": 0, "read_successes": 0,
        "read_retries": 0, "recovered_reads": 0, "read_failures": 0,
        "connect_attempts": 0, "connections": 0, "reconnects": 0,
        "connect_failures": 0, "read_timeouts": 0, "transport_errors": 0,
        "modbus_errors": 0, "invalid_responses": 0, "command_failures": 0,
        "last_response_ms": None, "mean_response_ms": None, "max_response_ms": None,
        "last_success_utc": None, "last_error_utc": None,
        "last_error_address": None, "last_error_kind": None, "errors_by_register": {},
    }


class YorkYKFCoordinator(DataUpdateCoordinator):
    """Komunikacja Modbus TCP z modułem hydraulicznym York YKF."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.host = entry.data[CONF_HOST]
        self.port = entry.data.get(CONF_PORT, 8899)
        self.slave = entry.data.get(CONF_SLAVE, 1)
        self._io_lock = asyncio.Lock()
        self.pending_targets = {}
        self._closing = False
        self._priority = asyncio.Event()
        self._priority.set()
        self.short_disabled_reason = None
        self.entry = entry
        self.intervals = poll_intervals(entry.options)
        self._block_times = {}
        self._needs_recovery = False
        self.read_timeout = entry.options.get("read_timeout", 2)
        self._total_response_ms = 0.0
        self.communication = new_stats()

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=gcd(*self.intervals.values())),
        )
        # Only the coordinator opens a new connection. Keep a separate 5s
        # transport timeout for writes. A shorter deadline applies to FC03.
        self.client = AsyncModbusTcpClient(
            host=self.host, port=self.port, timeout=5, retries=0, reconnect_delay=0
        )

    async def _ensure_connected(self) -> None:
        if self.client.connected:
            return
        stats = self.communication
        stats["connect_attempts"] += 1
        if not await self.client.connect():
            raise UpdateFailed("TCP connect failed")
        if stats["connections"]:
            stats["reconnects"] += 1
        stats["connections"] += 1

    def _read_error(self, address, reason):
        """Keep bounded diagnostic data without addresses of network hosts."""
        stats = self.communication
        stats["last_error_utc"] = datetime.now(timezone.utc).isoformat()
        stats["last_error_address"] = address
        stats["last_error_kind"] = reason
        blocks = stats["errors_by_register"]
        blocks[str(address)] = blocks.get(str(address), 0) + 1

    async def _read_registers(self, address: int, count: int) -> list[int]:
        """Only FC03 is retryable. Discard timed-out sockets before reuse."""
        stats = self.communication
        stats["read_requests"] += 1
        block = f"{address}:{count}"
        requests = stats["requests_by_block"]
        requests[block] = requests.get(block, 0) + 1
        for attempt in range(1, 4):
            deadline = None
            connecting = True
            try:
                async with asyncio.timeout(self.read_timeout):
                    await self._ensure_connected()
                connecting = False
                await asyncio.sleep(0.1)
                started = monotonic()
                stats["read_attempts"] += 1
                async with asyncio.timeout(self.read_timeout) as deadline:
                    result = await self.client.read_holding_registers(
                        address=address, count=count, device_id=self.slave,
                    )
            except asyncio.CancelledError:
                self.client.close()
                raise
            except (ModbusException, OSError, UpdateFailed) as err:
                self.client.close()
                # Older pymodbus wraps CancelledError in ModbusIOException.
                # Preserve external cancellation and classify our own deadline.
                if asyncio.current_task().cancelling():
                    raise asyncio.CancelledError from err
                if connecting:
                    reason = "connect_failures"
                elif (
                    (deadline is not None and deadline.expired())
                    or isinstance(err, TimeoutError)
                    or "No response received" in str(err)
                ):
                    reason = "read_timeouts"
                    timeouts = stats["timeouts_by_block"]
                    timeouts[block] = timeouts.get(block, 0) + 1
                else:
                    reason = "transport_errors"
                stats[reason] += 1
                self._read_error(address, reason)
                if attempt == 3:
                    stats["read_failures"] += 1
                    raise UpdateFailed(
                        f"Modbus read failed: address={address}, count={count}, attempts=3: {err}"
                    ) from err
            else:
                if result.isError():
                    code = getattr(result, "exception_code", None)
                    stats["modbus_errors"] += 1
                    self._read_error(address, f"modbus_exception_{code}")
                    # Busy, gateway path unavailable, gateway target timeout.
                    if code not in (6, 10, 11) or attempt == 3:
                        stats["read_failures"] += 1
                        raise UpdateFailed(f"Modbus exception {code} at address={address}")
                else:
                    words = getattr(result, "registers", None)
                    if (not isinstance(words, (list, tuple)) or len(words) != count
                            or any(type(v) is not int or not 0 <= v <= 65535 for v in words)):
                        stats["read_failures"] += 1
                        stats["invalid_responses"] += 1
                        self._read_error(address, "invalid_response")
                        self.client.close()
                        raise UpdateFailed(f"Invalid Modbus data at address={address}")
                    ms = round((monotonic() - started) * 1000, 1)
                    stats["last_response_ms"] = ms
                    stats["max_response_ms"] = max(stats["max_response_ms"] or 0, ms)
                    stats["read_successes"] += 1
                    self._total_response_ms += ms
                    stats["mean_response_ms"] = round(
                        self._total_response_ms / stats["read_successes"], 1
                    )
                    stats["last_success_utc"] = datetime.now(timezone.utc).isoformat()
                    if attempt > 1:
                        stats["recovered_reads"] += 1
                    return list(words)
            stats["read_retries"] += 1
            _LOGGER.debug("Retry %s/2 at register %s: %s", attempt, address, stats["last_error_kind"])
            await asyncio.sleep(0.5 * attempt)
        raise AssertionError("Unreachable retry state")

    @property
    def read_success_percent(self):
        stats = self.communication
        completed = stats["read_successes"] + stats["read_failures"]
        return round(100 * stats["read_successes"] / completed, 3) if completed else None

    @staticmethod
    def _packed_matches(plc):
        return plc[2] & 255 == plc[11] and plc[2] >> 8 == plc[12]

    async def _poll_settings(self, previous, full):
        """Keep address indexing intact. Reserved word 10 is never requested."""
        head = await self._read_registers(PLC_READ_START, PLC_READ_COUNT)
        if full or previous is None:
            forced = await self._read_registers(7, 3)
        else:
            forced = previous[7:10]

        verify_zones = (
            full or previous is None or not self.entry.options.get("short_poll", True)
            or self.short_disabled_reason or head[1:3] != previous[1:3]
            or head[5] != previous[5] or not self._packed_matches(previous)
        )
        zones = await self._read_registers(11, 2) if verify_zones else previous[11:13]
        plc = head + forced + [None] + zones
        if not self._packed_matches(plc):
            self.short_disabled_reason = "packed_targets_differ"
        if full or previous is None:
            self._block_times["full_plc"] = monotonic()
        return plc

    async def _async_update_data(self) -> dict:
        # Give queued clicks a bounded head start without interrupting active I/O.
        if not self._priority.is_set() and self.ready:
            try:
                async with asyncio.timeout(0.55):
                    await self._priority.wait()
            except TimeoutError:
                pass
        async with self._io_lock:
            try:
                return await self._poll_locked()
            except UpdateFailed:
                self._needs_recovery = True
                raise

    async def _poll_locked(self) -> dict:
        try:
            previous = self.data or {}
            # A failed poll forces a complete recovery poll.
            force = self._needs_recovery or not self.last_update_success or not previous
            now = monotonic()

            def due(key, interval):
                return force or now - self._block_times.get(key, float("-inf")) >= self.intervals[interval]

            plc = previous.get("raw_plc_registers")
            unit = previous.get("raw_unit_registers")
            limits = previous.get("raw_limit_registers")
            config = [previous.get("config_210"), previous.get("config_211")]
            fresh = set()
            full = due("full_plc", "configuration_interval")
            if plc is None or full or due("plc", "control_interval"):
                plc = await self._poll_settings(plc, full)
                self._block_times["plc"] = monotonic()
                fresh.add("plc")
            times = dict(self._block_times)
            # Publish only refreshed blocks on a partial failure. A first
            # refresh always needs the entire map, including the device type.
            try:
                if unit is None or due("unit", "telemetry_interval"):
                    unit = await self._read_registers(UNIT_READ_START, UNIT_READ_COUNT)
                    times["unit"] = monotonic()
                    fresh.add("unit")
                if limits is None or due("config", "configuration_interval"):
                    new_config = await self._read_registers(210, 2)
                    limits = await self._read_registers(200, 9)
                    config = new_config
                    times["config"] = monotonic()
            except UpdateFailed as err:
                if not previous or not fresh:
                    raise
                if not self._needs_recovery:
                    _LOGGER.warning("Partial York refresh, controls blocked: %s", err)
                self._needs_recovery = True
                partial = self._decode(plc, unit, config, limits)
                partial["fresh_blocks"] = sorted(fresh)
                self._block_times = times
                return partial
            data = self._decode(plc, unit, config, limits)
            self._block_times = times
            self._needs_recovery = False
            return data
        except UpdateFailed:
            raise
        except (ModbusException, OSError) as err:
            self.client.close()
            raise UpdateFailed(f"Błąd komunikacji Modbus: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Nieoczekiwany błąd York YKF: {err}") from err

    def _decode(self, plc, unit, config, limits):
        def reg(address: int) -> int:
            return unit[address - UNIT_READ_START]

        def temp(address: int):
            raw = reg(address)
            # 0xFFFF jest prawidłową wartością -1°C w kodzie U2.
            # 0x00FF pozostaje znacznikiem braku czujnika dla tej mapy.
            if raw == 0x00FF:
                return None
            value = _signed_register(raw)
            # Reject implausible values without treating -1°C as missing.
            return float(value) if -80 <= value <= 180 else None

        if limits[0] >> 8 != 0x07:
            raise UpdateFailed("Unrecognised device type; expected an air-to-water heat pump")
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
            "power": 1 if (plc[0] & 0x000F) else 0,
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
            "compressor_frequency": None if reg(100) == 0xFFFF else reg(100),
            "compressor_running": None if reg(100) == 0xFFFF else reg(100) > 0,
            "unit_mode": reg(101),
            "fan_speed": reg(102),
            "pmv_opening": reg(103),
            "t3_condenser_temp": temp(106),
            "compressor_discharge_temp": temp(108),
            "compressor_return_air_temp": temp(109),
            "t1_water_out_temp": temp(110) if self.entry.options.get("show_unverified_t1", False) else None,
            "t1b_temp": raw_t1b if t1b_enabled else None,
            "t2_liquid_temp": temp(112),
            "t2b_gas_temp": temp(113),
            "room_temp_ta": raw_ta if ta_supported else None,
            "dhw_temp_t5": temp(115) if cfg210 & (1 << 15) else None,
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
            "dc_bus_voltage": reg(134) * 10.0,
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

            "device_type": limits[0],
            "raw_limit_registers": limits,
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

    @property
    def ready(self):
        return self.last_update_success and not self._needs_recovery

    def block_available(self, block):
        fresh = (self.data or {}).get("fresh_blocks")
        return self.last_update_success and (fresh is None or block in fresh)

    @property
    def controls_enabled(self) -> bool:
        """Explicit opt-in; existing installations are also read-only by default."""
        return self.entry.options.get("enable_control", False)

    @property
    def dhw_control_enabled(self) -> bool:
        return self.controls_enabled and self.dhw_bit_confirmed

    @property
    def dhw_bit_confirmed(self) -> bool:
        return self.entry.options.get("confirm_dhw_bit2", False)

    @staticmethod
    def temperature_bounds(address: int, plc: list[int], limits: list[int]):
        """Decode device-provided bounds; reject invalid or ambiguous limits."""
        if address == 3:
            low, high, floor, ceiling = limits[6], limits[5], 34, 60
        elif address == 4:
            low, high, floor, ceiling = limits[8], limits[7], 20, 75
        elif address in (11, 12):
            shift = 0 if address == 11 else 8
            mode = plc[1]
            if mode not in (2, 3):
                return None
            lo_idx, hi_idx = (2, 1) if mode == 2 else (4, 3)
            low = (limits[lo_idx] >> shift) & 255
            high = (limits[hi_idx] >> shift) & 255
            floor, ceiling = (5, 25) if mode == 2 else (22, 70)
        else:
            return None
        return (low, high) if floor <= low <= high <= ceiling else None

    def displayed_bounds(self, address: int, fallback: tuple):
        data = self.data or {}
        plc, limits = data.get("raw_plc_registers"), data.get("raw_limit_registers")
        bounds = self.temperature_bounds(address, plc, limits) if plc and limits else None
        if bounds is None:
            return fallback
        return tuple(v / 2 for v in bounds) if address == 3 else bounds

    async def _verify_locked(self, address: int, values: list[int], masks: list[int]):
        # Acknowledgement alone is not proof that the controller applied a write.
        # Retry only reads, never the command itself.
        for delay in (0.05, 0.5, 1.0, 2.0, 2.0):
            await asyncio.sleep(delay)
            actual = await self._read_registers(address, len(values))
            # Check shared power permissions, function flags and both curve bytes.
            # Reserved bits outside the documented fields may vary by firmware.
            if all((a & m) == (v & m) for a, v, m in zip(actual, values, masks)):
                shared = {0: 0x000F, 5: 0x3CC0, 6: 0xFFFF}.get(address, 0)
                if (actual[0] ^ values[0]) & shared:
                    raise HomeAssistantError(
                        f"Unexpected change in shared register {address}; check controller"
                    )
                return actual
        raise HomeAssistantError(
            f"Modbus write not confirmed at register {address}; check the wired controller"
        )

    async def _apply_locked(self, address: int, values: list[int], masks: list[int]):
        if len(values) == 1:
            result = await self.client.write_register(address=address, value=values[0], device_id=self.slave)
        else:
            result = await self.client.write_registers(address=address, values=values, device_id=self.slave)
        if result.isError():
            raise HomeAssistantError(f"Modbus rejected write at register {address}: {result}")
        return await self._verify_locked(address, values, masks)

    def _validate_water_activation(self, mode, plc, limits):
        if mode not in (2, 3) or plc[5] & (1 << 12):
            return
        proposed = plc.copy()
        proposed[1] = mode
        bounds = self.temperature_bounds(11, proposed, limits)
        if bounds is None or not bounds[0] <= plc[11] <= bounds[1]:
            raise HomeAssistantError("Current water target is outside the requested mode limits; use the wired controller")

    async def async_request_target(self, address, value):
        """Coalesce concurrent climate calls. Never cancel an in-flight write."""
        if not self.controls_enabled or not self.ready or self._closing:
            raise HomeAssistantError("Control disabled or device unavailable")
        if address == 4 and (not self.dhw_control_enabled or not self.data["config_210"] & (1 << 15)):
            raise HomeAssistantError("Confirm DHW BIT2 before changing its target")
        if address not in (4, 11) or type(value) is not int:
            raise HomeAssistantError("Invalid target")
        data = self.data
        bounds = self.temperature_bounds(address, data["raw_plc_registers"], data["raw_limit_registers"])
        if not bounds or not bounds[0] <= value <= bounds[1]:
            raise HomeAssistantError("Target outside current device limits")
        if address == 11 and (data["function_settings"] & 4096 or data["plc_power_flags"] & 1):
            raise HomeAssistantError("Manual water setpoint unavailable")
        started = monotonic()
        token = (object(), value)
        self.pending_targets[address] = token
        self._priority.clear()
        try:
            self.async_update_listeners()
            await asyncio.sleep(0.4)
            if self.pending_targets.get(address) is not token:
                self.communication["coalesced_targets"] += 1
                return
            if await self._command("register", address, value, token=token):
                self.communication["last_target_ms"] = round((monotonic() - started) * 1000)
        finally:
            if self.pending_targets.get(address) is token:
                self.pending_targets.pop(address)
                if not self.pending_targets:
                    self._priority.set()
                if not self._closing:
                    self.async_update_listeners()

    async def _command(self, kind, address, value, position=None, *, token=None):
        started = monotonic()
        if self._closing:
            raise HomeAssistantError("Integration unloading")
        if token is None:
            # A later mode, power or direct number command supersedes queued clicks.
            superseded = None
            if kind == "mode" or (kind == "bit" and (address, position) in {(0, 0), (0, 1), (5, 12)}):
                superseded = 11
            elif kind == "bit" and (address, position) == (0, 2):
                superseded = 4
            elif kind == "register":
                superseded = address
            if self.pending_targets.pop(superseded, None):
                self.async_update_listeners()
            if not self.pending_targets:
                self._priority.set()
        if not self.controls_enabled:
            raise HomeAssistantError("Control is disabled; enable it in integration options after checking the register map")
        if self._needs_recovery or not self.last_update_success:
            raise HomeAssistantError("Latest telemetry update failed; control is blocked until communication recovers")
        attempted = False
        try:
            async with self._io_lock:
                if self._needs_recovery or not self.last_update_success:
                    raise HomeAssistantError("Latest telemetry update failed; control is blocked until communication recovers")
                if self._closing or (token and self.pending_targets.get(address) is not token):
                    return False
                attempted = True
                head = await self._read_registers(PLC_READ_START, PLC_READ_COUNT)
                previous = self.data["raw_plc_registers"]
                # Always verify separate zone targets before using them to
                # validate a command. Never rely on the packed mirror for writes.
                check_zones = (
                    address in (11, 12) or (kind == "mode" and value != 0)
                    or (kind == "bit" and address == 0 and position == 1 and value)
                    or head[1:3] != previous[1:3] or head[5] != previous[5]
                    or not self._packed_matches(previous)
                )
                zones = await self._read_registers(11, 2) if check_zones else previous[11:13]
                plc = head + previous[7:10] + [None] + zones
                limits = await self._read_registers(200, 9)
                # Zone 1 manual target permission depends on fresh PLC flags,
                # mode and limits. It never uses capability bits 210/211.
                cache_ok = (
                    kind == "register" and address == 11
                    and monotonic() - self._block_times.get("config", float("-inf")) < self.intervals["configuration_interval"]
                    and "config_210" in self.data and "config_211" in self.data
                )
                if cache_ok:
                    cfg210, cfg211 = self.data["config_210"], self.data["config_211"]
                else:
                    cfg210, cfg211 = await self._read_registers(210, 2)
                if self._closing or (token and self.pending_targets.get(address) is not token):
                    return False
                if limits[0] >> 8 != 0x07:
                    raise HomeAssistantError("Unrecognised device type; writes blocked")
                if kind == "mode":
                    # The operating mode is shared between zones.
                    if value != 0 and plc[0] & 0x0009:
                        raise HomeAssistantError("Another CO control channel is enabled; use the wired controller")
                    if value in (1, 3) and not cfg210 & (1 << 7):
                        raise HomeAssistantError("Heating is not enabled in device configuration")
                    if value in (1, 2) and not cfg210 & (1 << 9):
                        raise HomeAssistantError("Cooling is not enabled in device configuration")
                    if value != plc[1] or not plc[0] & 2:
                        self._validate_water_activation(value, plc, limits)
                    if value == 0:
                        updated = plc[0] & ~2
                        if updated != plc[0]:
                            plc[0:1] = await self._apply_locked(0, [updated], [2])
                    else:
                        updated = plc[0] | 2
                        if updated != plc[0] or value != plc[1]:
                            # FC16 avoids separate mode/enable commands. No FC06 fallback.
                            plc[0:2] = await self._apply_locked(0, [updated, value], [2, 0xFFFF])
                elif kind == "register":
                    bounds = self.temperature_bounds(address, plc, limits)
                    if bounds is None or not bounds[0] <= value <= bounds[1]:
                        raise HomeAssistantError(f"Temperature outside verified device bounds (register {address}, bounds {bounds})")
                    if address == 3 and not cfg210 & (1 << 4):
                        raise HomeAssistantError("Room temperature control is not configured")
                    if address == 4 and (not self.dhw_control_enabled or not cfg210 & (1 << 15)):
                        raise HomeAssistantError("Confirm DHW BIT2 and enable DHW before changing its target")
                    if address == 12 and not cfg211 & (1 << 3):
                        raise HomeAssistantError("Zone 2 is not configured")
                    if address == 11 and plc[0] & 1:
                        raise HomeAssistantError("Water target is not the active room control channel")
                    if address in (11, 12) and plc[5] & (1 << (12 if address == 11 else 13)):
                        raise HomeAssistantError("Manual water setpoint blocked while weather curve is enabled")
                    if value != plc[address]:
                        plc[address:address + 1] = await self._apply_locked(address, [value], [0xFFFF])
                elif kind == "bit":
                    if address == 0 and position == 2:
                        if not self.dhw_control_enabled or not cfg210 & (1 << 15):
                            raise HomeAssistantError("DHW BIT2 mapping must be confirmed and DHW enabled before control")
                    if address == 0 and position == 0 and not cfg210 & (1 << 4):
                        raise HomeAssistantError("Room control is not configured")
                    if address == 0 and position == 1 and value:
                        if plc[0] & 0x0009:
                            raise HomeAssistantError("Another CO control channel is enabled")
                        if plc[1] not in (1, 2, 3) or (plc[1] in (1, 3) and not cfg210 & (1 << 7)) or (plc[1] in (1, 2) and not cfg210 & (1 << 9)):
                            raise HomeAssistantError("Configured mode is not permitted")
                        if not plc[0] & 2:
                            self._validate_water_activation(plc[1], plc, limits)
                    if address == 0 and position == 0 and value:
                        if plc[0] & 0x000A:
                            raise HomeAssistantError("Another water control channel is already enabled")
                        if plc[1] not in (1, 2, 3) or (plc[1] in (1, 3) and not cfg210 & (1 << 7)) or (plc[1] in (1, 2) and not cfg210 & (1 << 9)):
                            raise HomeAssistantError("Configured mode is not permitted")
                    if address == 5 and position == 13 and not cfg211 & (1 << 3):
                        raise HomeAssistantError("Zone 2 is not configured")
                    if address == 5 and position == 11 and not cfg210 & (1 << 12):
                        raise HomeAssistantError("DHW circulation pump is not supported")
                    mask = 1 << position
                    updated = (plc[address] | mask) if value else (plc[address] & ~mask)
                    if updated != plc[address]:
                        plc[address:address + 1] = await self._apply_locked(address, [updated], [mask])
                elif kind == "byte":
                    if position == 8 and not cfg211 & (1 << 3):
                        raise HomeAssistantError("Zone 2 is not configured")
                    mask = 255 << position
                    updated = (plc[address] & ~mask) | (value << position)
                    if updated != plc[address]:
                        plc[address:address + 1] = await self._apply_locked(address, [updated], [mask])
                # Publish only a controller readback, not the requested value.
                # Preserve the last telemetry sample and its original deadline.
                data = self._decode(plc, self.data["raw_unit_registers"], [cfg210, cfg211], limits)
                self._block_times["plc"] = monotonic()
                if not cache_ok:
                    self._block_times["config"] = monotonic()
                self.communication["last_command_ms"] = round((monotonic() - started) * 1000)
                # async_set_updated_data would postpone the telemetry timer.
                self.data = data
                self.async_update_listeners()
        except asyncio.CancelledError:
            if attempted:
                self._needs_recovery = True
                self.client.close()
            raise
        except Exception as err:
            self.communication["command_failures"] += 1
            if attempted:
                self._needs_recovery = True
                self._block_times.clear()
            if not isinstance(err, HomeAssistantError):
                self.client.close()
            if asyncio.current_task().cancelling():
                raise asyncio.CancelledError from err
            # Read-only recovery after an ambiguous command; never replay a write.
            await self.async_refresh()
            if isinstance(err, HomeAssistantError):
                raise
            raise HomeAssistantError(f"Modbus command not confirmed; check device state: {err}") from err
        return True

    async def async_write_register(self, address: int, value: int) -> bool:
        if address not in (3, 4, 11, 12) or type(value) is not int or not 0 <= value <= 0xFFFF:
            raise HomeAssistantError("Register or value is not permitted")
        return await self._command("register", address, value)

    async def async_write_bit(self, address: int, bit: int, enabled: bool) -> bool:
        if (address, bit) not in {(0, 0), (0, 1), (0, 2), (5, 6), (5, 7), (5, 10), (5, 11), (5, 12), (5, 13)} or type(enabled) is not bool:
            raise HomeAssistantError("Bit write is not permitted")
        return await self._command("bit", address, enabled, bit)

    async def async_write_byte(self, address: int, shift: int, value: int) -> bool:
        if address != 6 or shift not in (0, 8) or type(value) is not int or not 1 <= value <= 9:
            raise HomeAssistantError("Curve write is not permitted")
        return await self._command("byte", address, value, shift)

    async def async_set_co_mode(self, mode: int):
        if type(mode) is not int or mode not in (0, 1, 2, 3):
            raise HomeAssistantError("Unsupported CO mode")
        return await self._command("mode", 0, mode)

    async def async_shutdown(self) -> None:
        self._closing = True
        self.pending_targets.clear()
        self._priority.set()
        await super().async_shutdown()
        async with self._io_lock:
            self.client.close()

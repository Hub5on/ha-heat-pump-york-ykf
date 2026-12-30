"""Basic offline checks for the York YKF integration."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.york_ykf.coordinator import YorkYKFCoordinator, _signed_register

INTEGRATION = ROOT / "custom_components" / "york_ykf"


def test_manifest_has_required_hacs_metadata():
    manifest = json.loads((INTEGRATION / "manifest.json").read_text())
    assert manifest["domain"] == "york_ykf"
    assert manifest["name"] == "York YKF Heat Pump"
    assert manifest["version"]
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "local_polling"
    assert manifest["requirements"]


def test_hacs_json_declares_integration():
    hacs = json.loads((ROOT / "hacs.json").read_text())
    assert hacs["name"] == "York YKF Heat Pump"


def test_translations_are_valid_json():
    strings = json.loads((INTEGRATION / "strings.json").read_text())
    english = json.loads((INTEGRATION / "translations" / "en.json").read_text())
    polish = json.loads((INTEGRATION / "translations" / "pl.json").read_text())
    assert strings
    assert english
    assert polish
    assert english.keys() == polish.keys()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0x0000, 0),
        (0x0001, 1),
        (0x7FFF, 32767),
        (0x8000, -32768),
        (0xFFFF, -1),
    ],
)
def test_signed_register_conversion(raw, expected):
    assert _signed_register(raw) == expected


from unittest.mock import AsyncMock, MagicMock
from homeassistant.exceptions import HomeAssistantError
import asyncio


@pytest.mark.asyncio
@pytest.mark.parametrize("address,value", [(-1,1),(13,1),(10,1),(0,1),(11,-1),(11,65536),(11,25.5),(7,1),(8,1),(9,1)])
async def test_invalid_register(address,value):
    coordinator = object.__new__(YorkYKFCoordinator)
    with pytest.raises(HomeAssistantError):
        await coordinator.async_write_register(address,value)


@pytest.mark.asyncio
@pytest.mark.parametrize("address,bit", [(0,16),(5,4),(10,0),(0,3),(5,8)])
async def test_invalid_bit(address,bit):
    coordinator = object.__new__(YorkYKFCoordinator)
    with pytest.raises(HomeAssistantError):
        await coordinator.async_write_bit(address,bit,True)


@pytest.mark.asyncio
@pytest.mark.parametrize("address,shift,value", [(0,0,1),(6,4,1),(6,8,0),(6,0,10)])
async def test_invalid_curve(address,shift,value):
    coordinator = object.__new__(YorkYKFCoordinator)
    with pytest.raises(HomeAssistantError):
        await coordinator.async_write_byte(address,shift,value)


def fake_coordinator(enabled=True, confirm=False):
    c = object.__new__(YorkYKFCoordinator)
    c.last_update_success = True
    c.intervals = {"control_interval": 5, "telemetry_interval": 15, "configuration_interval": 60}
    c._block_times = {}
    c.pending_targets = {}
    c._priority = asyncio.Event()
    c._priority.set()
    c._closing = False
    c.short_disabled_reason = None
    c._needs_recovery = False
    from custom_components.york_ykf.coordinator import new_stats
    c.communication = new_stats()
    c.read_timeout = 2
    c._total_response_ms = 0.0
    c.async_update_listeners = MagicMock()
    c.data = {"raw_unit_registers": [0] * 47}
    c.async_set_updated_data = MagicMock()
    c.entry = MagicMock(options={"enable_control":enabled,"confirm_dhw_bit2":confirm})
    c._io_lock = asyncio.Lock()
    c.client = MagicMock()
    c.slave = 1
    c._ensure_connected = AsyncMock()
    c.async_refresh = AsyncMock()
    plc = [4,3,0x2626,42,45,0,0x0403,0,0,0,None,38,38]
    c.data["raw_plc_registers"] = plc.copy()
    async def apply(address, values, masks):
        return values.copy()
    c._apply_locked = AsyncMock(side_effect=apply)
    limits = [0x0712,0x1919,0x0505,0x3737,0x1616,60,34,60,40]
    async def read(address,count):
        return {0:plc[:7],7:plc[7:10],11:plc[11:13],200:limits,210:[(1<<15)|(1<<7)|(1<<9)|(1<<4),1<<3]}[address]
    c._read_registers = AsyncMock(side_effect=read)
    return c,plc,limits


@pytest.mark.asyncio
async def test_default_read_only():
    c,_,_ = fake_coordinator(False)
    with pytest.raises(HomeAssistantError):
        await c.async_write_register(11,38)
    c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_dhw_requires_explicit_confirmation():
    c,_,_ = fake_coordinator()
    with pytest.raises(HomeAssistantError):
        await c.async_write_bit(0,2,False)
    c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_co_mode_preserves_dhw():
    c,_,_ = fake_coordinator()
    await c.async_set_co_mode(3)
    c._apply_locked.assert_awaited_once_with(0,[6,3],[2,65535])


@pytest.mark.asyncio
async def test_dhw_write_preserves_co():
    c,plc,_ = fake_coordinator(confirm=True)
    plc[0] = 6
    await c.async_write_bit(0,2,False)
    c._apply_locked.assert_awaited_once_with(0,[2],[4])


@pytest.mark.asyncio
async def test_curve_preserves_other_zone():
    c,_,_ = fake_coordinator()
    await c.async_write_byte(6,0,9)
    c._apply_locked.assert_awaited_once_with(6,[0x0409],[255])


@pytest.mark.asyncio
async def test_reject_out_of_bounds_or_weather_curve():
    c,plc,_ = fake_coordinator()
    with pytest.raises(HomeAssistantError):
        await c.async_write_register(11,70)
    plc[5] = 1<<12
    with pytest.raises(HomeAssistantError):
        await c.async_write_register(11,40)
    c._apply_locked.assert_not_awaited()


def test_mode_specific_bounds():
    c,plc,limits = fake_coordinator()
    assert c.temperature_bounds(11,plc,limits) == (22,55)
    plc[1] = 2
    assert c.temperature_bounds(11,plc,limits) == (5,25)
    plc[1] = 1
    assert c.temperature_bounds(11,plc,limits) is None
    assert c.temperature_bounds(3,plc,limits) == (34,60)
    assert c.temperature_bounds(4,plc,limits) == (40,60)


@pytest.mark.asyncio
async def test_readback_rejects_mismatch(monkeypatch):
    c,_,_ = fake_coordinator()
    monkeypatch.setattr(asyncio,"sleep",AsyncMock())
    c._read_registers = AsyncMock(return_value=[0] * 13)
    with pytest.raises(HomeAssistantError):
        await c._verify_locked(0,[2],[2])
    assert c._read_registers.await_count == 5


@pytest.mark.asyncio
async def test_readback_accepts_delayed_update(monkeypatch):
    c,_,_ = fake_coordinator()
    monkeypatch.setattr(asyncio,"sleep",AsyncMock())
    c._read_registers = AsyncMock(side_effect=[[4] + [0] * 12, [6] + [0] * 12])
    await c._verify_locked(0,[6],[2])
    assert c._read_registers.await_count == 2

@pytest.mark.asyncio
async def test_poll_decodes_signed_temperatures_and_scales():
    c,plc,limits = fake_coordinator()
    unit = [0] * 47
    for address,value in {100:55,101:3,104:33,105:35,107:0xFFFF,111:25,115:45,120:37,121:255,134:37,138:125,140:450,143:1,144:2,145:3,146:4}.items():
        unit[address-100] = value
    async def read(address,count):
        return {0:plc[:7],7:plc[7:10],11:plc[11:13],100:unit,200:limits,210:[(1<<15)|(1<<7),1<<1]}[address]
    c._read_registers = AsyncMock(side_effect=read)
    c.data = None
    data = await c._async_update_data()
    assert data["ambient_temp"] == -1
    assert data["compressor_running"] is True
    assert data["room_air_setpoint"] == 21
    assert data["buffer_temp_tbt1"] == 37
    assert data["buffer_temp_tbt2"] is None
    assert data["t1b_temp"] is None
    assert data["dhw_temp_t5"] == 45
    assert data["water_flow"] == 1.25
    assert data["hydraulic_module_power"] == 4.5
    assert data["dc_bus_voltage"] == 370
    assert data["electric_energy_counter_raw"] == 65538
    assert data["output_energy_counter_raw"] == 196612


@pytest.mark.asyncio
async def test_short_read_and_invalid_words():
    from homeassistant.helpers.update_coordinator import UpdateFailed
    c,_,_ = fake_coordinator()
    c._read_registers = YorkYKFCoordinator._read_registers.__get__(c)
    response = MagicMock()
    response.isError.return_value = False
    response.registers = [0]
    c.client.read_holding_registers = AsyncMock(return_value=response)
    with pytest.raises(UpdateFailed):
        await c._read_registers(100,2)
    response.registers = [0,65536]
    with pytest.raises(UpdateFailed):
        await c._read_registers(100,2)


@pytest.mark.asyncio
async def test_mode_change_rejects_incompatible_existing_target():
    c,_,_ = fake_coordinator()
    with pytest.raises(HomeAssistantError):
        await c.async_set_co_mode(2)
    c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_readback_and_write_ack():
    c,_,_ = fake_coordinator()
    c._apply_locked = YorkYKFCoordinator._apply_locked.__get__(c)
    c._verify_locked = AsyncMock()
    response = MagicMock()
    response.isError.return_value = True
    c.client.write_register = AsyncMock(return_value=response)
    with pytest.raises(HomeAssistantError):
        await c._apply_locked(11,[40],[65535])
    c._verify_locked.assert_not_awaited()
    response.isError.return_value = False
    await c._apply_locked(11,[40],[65535])
    c._verify_locked.assert_awaited_once_with(11,[40],[65535])


@pytest.mark.asyncio
async def test_transport_timeout_retries_only_read(monkeypatch):
    from pymodbus.exceptions import ModbusException
    c, _, _ = fake_coordinator()
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    c._read_registers = YorkYKFCoordinator._read_registers.__get__(c)
    response = MagicMock(registers=[37])
    response.isError.return_value = False
    c.client.read_holding_registers = AsyncMock(side_effect=[ModbusException("timeout"), response])
    assert await c._read_registers(134, 1) == [37]
    assert c.client.read_holding_registers.await_count == 2
    assert c.client.close.call_count == 1
    assert c._ensure_connected.await_count == 2


@pytest.mark.asyncio
async def test_transport_timeout_reports_address(monkeypatch):
    from pymodbus.exceptions import ModbusException
    from homeassistant.helpers.update_coordinator import UpdateFailed
    c, _, _ = fake_coordinator()
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    c._read_registers = YorkYKFCoordinator._read_registers.__get__(c)
    c.client.read_holding_registers = AsyncMock(side_effect=ModbusException("timeout"))
    with pytest.raises(UpdateFailed, match="address=100, count=47, attempts=3"):
        await c._read_registers(100, 47)
    assert c.client.read_holding_registers.await_count == 3


@pytest.mark.asyncio
async def test_failed_telemetry_blocks_writes():
    c, _, _ = fake_coordinator()
    c.last_update_success = False
    with pytest.raises(HomeAssistantError, match="Latest telemetry update failed"):
        await c.async_write_register(11, 40)
    c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_write_timeout_not_replayed():
    from pymodbus.exceptions import ModbusException
    c, _, _ = fake_coordinator()
    c._apply_locked = YorkYKFCoordinator._apply_locked.__get__(c)
    c._verify_locked = AsyncMock()
    c.client.write_register = AsyncMock(side_effect=ModbusException("timeout"))
    with pytest.raises(ModbusException):
        await c._apply_locked(11, [40], [65535])
    c.client.write_register.assert_awaited_once()
    c._verify_locked.assert_not_awaited()


@pytest.mark.asyncio
async def test_command_publishes_confirmed_settings_without_full_poll():
    c, _, _ = fake_coordinator()
    await c.async_write_register(11, 40)
    c.async_set_updated_data.assert_not_called()
    c.async_update_listeners.assert_called_once()
    published = c.data
    assert published["target_temp"] == 40
    assert published["t1s_zone1"] == 40
    assert published["raw_plc_registers"][11] == 40
    c.async_refresh.assert_not_awaited()
    assert "unit" not in c._block_times


@pytest.mark.asyncio
async def test_poll_only_due_blocks(monkeypatch):
    from custom_components.york_ykf import coordinator as module
    c, plc, limits = fake_coordinator()
    c.data = None
    clock = [100.0]
    monkeypatch.setattr(module, "monotonic", lambda: clock[0])
    blocks = {0: plc[:7], 7: plc[7:10], 11: plc[11:13], 100: [0]*47, 200: limits, 210: [1<<7, 0]}
    c._read_registers = AsyncMock(side_effect=lambda address, count: blocks[address])
    c.data = await c._async_update_data()
    assert c._read_registers.await_count == 6
    c._read_registers.reset_mock()
    clock[0] += 5
    c.data = await c._async_update_data()
    c._read_registers.assert_awaited_once_with(0, 7)
    c._read_registers.reset_mock()
    clock[0] += 10
    c.data = await c._async_update_data()
    assert [call.args[0] for call in c._read_registers.await_args_list] == [0,100]
    c._read_registers.reset_mock()
    c.last_update_success = False
    await c._async_update_data()
    assert c._read_registers.await_count == 6


def test_t1_optional_and_t5_configuration_filter():
    c, plc, limits = fake_coordinator()
    unit = [0]*47
    unit[10], unit[15] = 38, 25
    data = c._decode(plc, unit, [0,0], limits)
    assert data["t1_water_out_temp"] is None
    assert data["dhw_temp_t5"] is None
    c.entry.options["show_unverified_t1"] = True
    data = c._decode(plc, unit, [1<<15,0], limits)
    assert data["t1_water_out_temp"] == 38
    assert data["dhw_temp_t5"] == 25


def test_poll_options_validation():
    from custom_components.york_ykf.const import poll_intervals
    assert poll_intervals({}) == {"control_interval": 30, "telemetry_interval": 15, "configuration_interval": 300}
    assert poll_intervals({"control_interval": 1, "telemetry_interval": 30})["control_interval"] == 30
    assert poll_intervals({"telemetry_interval": 30})["telemetry_interval"] == 30


@pytest.mark.asyncio
async def test_ambiguous_write_blocks_until_full_recovery():
    c, _, _ = fake_coordinator()
    c._apply_locked.side_effect = HomeAssistantError("unconfirmed")
    with pytest.raises(HomeAssistantError, match="unconfirmed"):
        await c.async_write_register(11, 40)
    assert c._needs_recovery
    c.async_set_updated_data.assert_not_called()
    with pytest.raises(HomeAssistantError, match="communication recovers"):
        await c.async_write_register(11, 41)
    assert c._apply_locked.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("switch", [True, False])
async def test_invalid_manual_target_blocks_reenable(switch):
    c, plc, _ = fake_coordinator()
    plc[11] = 60
    with pytest.raises(HomeAssistantError, match="outside"):
        if switch:
            await c.async_write_bit(0, 1, True)
        else:
            await c.async_set_co_mode(3)
    c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("addr,wanted,actual,mask", [
    (0, 6, 2, 2), (0, 6, 4, 4), (5, 64, 1088, 64), (6, 0x403, 0x503, 255)
])
async def test_unrelated_changes_reject_confirmation(monkeypatch, addr, wanted, actual, mask):
    c, plc, _ = fake_coordinator()
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    plc[addr] = actual
    c._read_registers = AsyncMock(return_value=[actual])
    with pytest.raises(HomeAssistantError, match="Unexpected change"):
        await c._verify_locked(addr, [wanted], [mask])


@pytest.mark.asyncio
@pytest.mark.parametrize("confirmed", [True, False])
async def test_dhw_setpoint_opt_in(confirmed):
    c, _, _ = fake_coordinator(confirm=confirmed)
    if confirmed:
        await c.async_write_register(4, 46)
        c._apply_locked.assert_awaited_once()
    else:
        with pytest.raises(HomeAssistantError, match="BIT2"):
            await c.async_write_register(4, 46)
        c._apply_locked.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("failed,expected", [(100, ["plc"]), (210, ["plc", "unit"]), (200, ["plc", "unit"])])
async def test_partial_poll_and_full_recovery(failed, expected):
    from homeassistant.helpers.update_coordinator import UpdateFailed
    from custom_components.york_ykf.sensor import YorkYKFSensor
    c, plc, limits = fake_coordinator()
    unit = [0] * 47
    c.data = c._decode(plc.copy(), unit.copy(), [0, 0], limits)
    blocks = {0: plc[:7], 7: plc[7:10], 11: plc[11:13], 100: unit, 210: [1 << 7, 0], 200: limits}
    def read(address, count):
        if address == failed:
            raise UpdateFailed("transport error")
        return plc[address:address+count] if address < 13 else blocks[address]
    c._read_registers = AsyncMock(side_effect=read)
    plc[11] = 40
    unit[5] = 33
    c.data = await c._async_update_data()
    assert c.data["fresh_blocks"] == expected
    assert not c.ready
    assert c.data["config_210"] == 0
    assert c.data["target_temp"] == 40
    sensor = YorkYKFSensor(c, MagicMock(), "water_out_temp", "test", "°C", "temperature")
    assert sensor.available == (failed != 100)
    with pytest.raises(HomeAssistantError, match="blocked"):
        await c.async_write_register(11, 42)
    c._apply_locked.assert_not_awaited()
    failed = None
    c._read_registers.reset_mock()
    c.data = await c._async_update_data()
    assert c._read_registers.await_count == 6
    assert c.ready and sensor.available and sensor.native_value == 33


@pytest.mark.asyncio
async def test_connect_failure_counted_on_first_poll(monkeypatch):
    from homeassistant.helpers.update_coordinator import UpdateFailed
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    c, _, _ = fake_coordinator()
    c.data = None
    del c._read_registers, c._ensure_connected
    c.client.connected = False
    c.client.connect = AsyncMock(return_value=False)
    with pytest.raises(UpdateFailed, match="attempts=3"):
        await c._async_update_data()
    assert c.client.connect.await_count == 3
    assert not c.ready
    assert c.communication["connect_failures"] == 3
    assert c.communication["read_failures"] == 1
    assert c.communication["read_attempts"] == 0
    assert c.read_success_percent == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("code", [2, 6, 10, 11])
async def test_modbus_exception_policy(monkeypatch, code):
    from homeassistant.helpers.update_coordinator import UpdateFailed
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    c, _, _ = fake_coordinator()
    del c._read_registers
    error = MagicMock(exception_code=code)
    error.isError.return_value = True
    ok = MagicMock(registers=[33])
    ok.isError.return_value = False
    c.client.read_holding_registers = AsyncMock(side_effect=[error, ok])
    if code == 2:
        with pytest.raises(UpdateFailed):
            await c._read_registers(100, 1)
        assert c.client.read_holding_registers.await_count == 1
    else:
        assert await c._read_registers(100, 1) == [33]
        assert c.communication["recovered_reads"] == 1
        assert c.read_success_percent == 100
    assert c.communication["errors_by_register"] == {"100": 1}


@pytest.mark.asyncio
async def test_cancelled_write_blocks_next_command():
    c, _, _ = fake_coordinator()
    c._apply_locked.side_effect = asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        await c.async_write_register(11, 40)
    with pytest.raises(HomeAssistantError, match="blocked"):
        await c.async_write_register(11, 41)
    c._apply_locked.assert_awaited_once()
    c.client.close.assert_called_once()


@pytest.mark.asyncio
async def test_external_cancel_does_not_retry_wrapped_cancel():
    from pymodbus.exceptions import ModbusException
    c, _, _ = fake_coordinator()
    del c._read_registers
    sent = asyncio.Event()
    async def older_client(**kwargs):
        sent.set()
        try:
            await asyncio.Future()
        except asyncio.CancelledError as err:
            raise ModbusException("cancelled") from err
    c.client.read_holding_registers = AsyncMock(side_effect=older_client)
    task = asyncio.create_task(c._read_registers(0, 7))
    await asyncio.wait_for(sent.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    c.client.read_holding_registers.assert_awaited_once()
    assert c.communication["read_retries"] == 0


@pytest.mark.asyncio
async def test_short_poll_and_packed_change():
    c, plc, limits = fake_coordinator()
    plc[2] = 38 * 257
    c.data = c._decode(plc.copy(), [0]*47, [128, 0], limits)
    from time import monotonic
    c._block_times = dict(full_plc=monotonic(), config=monotonic(), unit=monotonic())
    c._read_registers = AsyncMock(side_effect=lambda addr, count: plc[addr:addr+count])
    c.data = await c._async_update_data()
    c._read_registers.assert_awaited_once_with(0, 7)
    assert c.data["t1s_zone1"] == 38
    plc[2] += 1
    del c._block_times["plc"]
    c.data = await c._async_update_data()
    assert c._read_registers.await_args.args == (11, 2)
    assert c.short_disabled_reason == "packed_targets_differ"
    assert c.data["t1s_zone1"] == 38
    await c._poll_settings(plc, False)
    assert c._read_registers.await_args.args == (11, 2)


@pytest.mark.asyncio
async def test_short_failure_requires_full_poll():
    from homeassistant.helpers.update_coordinator import UpdateFailed
    c, plc, _ = fake_coordinator()
    plc[2] = 38*257
    c._read_registers = AsyncMock(side_effect=[UpdateFailed("timeout"), plc[:7], plc[7:10], plc[11:]])
    with pytest.raises(UpdateFailed):
        await c._poll_settings(plc, False)
    assert await c._poll_settings(plc, True) == plc
    assert c._read_registers.await_args.args == (11, 2)


@pytest.mark.asyncio
async def test_preview_rollback_and_priority():
    from custom_components.york_ykf.climate import YorkYKFClimate
    c, plc, limits = fake_coordinator()
    c.data = c._decode(plc, [0]*47, [128, 0], limits)
    entity = YorkYKFClimate(c, MagicMock())
    c._apply_locked.side_effect = HomeAssistantError("unconfirmed")
    task = asyncio.create_task(entity.async_set_temperature(temperature=41))
    await asyncio.sleep(0)
    assert entity.native_target_temperature == 38
    assert entity.extra_state_attributes["pending_temperature"] == 41
    c.entry.options["preview_target"] = True
    assert entity.native_target_temperature == 41
    assert entity.extra_state_attributes["confirmed_temperature"] == 38
    assert not c._priority.is_set()
    with pytest.raises(HomeAssistantError):
        await task
    assert c._priority.is_set()
    assert entity.native_target_temperature == 38 and not c.pending_targets


@pytest.mark.asyncio
async def test_mode_supersedes_waiting_temperature():
    c, plc, limits = fake_coordinator()
    c.data = c._decode(plc, [0]*47, [128, 0], limits)
    task = asyncio.create_task(c.async_request_target(11, 42))
    await asyncio.sleep(0)
    await c.async_set_co_mode(0)
    await task
    c._apply_locked.assert_not_awaited()
    assert not c.pending_targets


@pytest.mark.asyncio
async def test_fresh_limits_even_on_cache_hit():
    from time import monotonic
    c, plc, limits = fake_coordinator()
    c.data = c._decode(plc, [0]*47, [128, 0], limits.copy())
    c._block_times["config"] = then = monotonic()
    await c.async_write_register(11, 40)
    assert c._block_times["config"] == then
    assert [call.args[0] for call in c._read_registers.await_args_list] == [0, 11, 200]
    limits[3] = 0x3727
    with pytest.raises(HomeAssistantError):
        await c.async_write_register(11, 41)
    c._apply_locked.assert_awaited_once()


@pytest.mark.asyncio
async def test_two_independent_targets_and_power_off():
    c, plc, limits = fake_coordinator(confirm=True)
    c.data = c._decode(plc, [0]*47, [0x8080, 0], limits)
    heating = asyncio.create_task(c.async_request_target(11, 42))
    dhw = asyncio.create_task(c.async_request_target(4, 48))
    await asyncio.sleep(0)
    await c.async_set_co_mode(0)
    await asyncio.gather(heating, dhw)
    c._apply_locked.assert_awaited_once_with(4, [48], [65535])
    assert not c.pending_targets and c._priority.is_set()


@pytest.mark.asyncio
async def test_setup_reads_split_ranges_without_reserved_word(monkeypatch):
    from custom_components.york_ykf import config_flow
    client = MagicMock()
    client.connect = AsyncMock(return_value=True)
    async def read(address, count, device_id):
        assert not address <= 10 < address + count
        reply = MagicMock()
        reply.isError.return_value = False
        reply.registers = [0x0742 if address == 200 else 0] * count
        return reply
    client.read_holding_registers = AsyncMock(side_effect=read)
    monkeypatch.setattr(config_flow, "AsyncModbusTcpClient", lambda **kwargs: client)
    assert await config_flow.validate_connection({"host": "localhost", "port": 8899, "slave": 1})
    assert [(call.kwargs["address"], call.kwargs["count"])
            for call in client.read_holding_registers.await_args_list] == [
        (0, 7), (7, 3), (11, 2), (100, 47), (200, 9), (210, 2)]
    client.close.assert_called_once()


@pytest.mark.asyncio
async def test_split_ranges_with_short_option_disabled():
    c, plc, _ = fake_coordinator()
    c.entry.options["short_poll"] = False
    plc[7:10] = [1, 2, 1]
    result = await c._poll_settings(None, True)
    assert result == plc and result[10] is None
    c._read_registers.reset_mock()
    await c._poll_settings(result, False)
    assert [call.args for call in c._read_registers.await_args_list] == [(0, 7), (11, 2)]


@pytest.mark.asyncio
async def test_zone_verification_failure_never_writes():
    from homeassistant.helpers.update_coordinator import UpdateFailed
    c, plc, _ = fake_coordinator()
    c._read_registers.side_effect = [plc[:7], UpdateFailed("missing zone targets")]
    with pytest.raises(HomeAssistantError):
        await c.async_write_register(11, 39)
    assert c._needs_recovery
    c._apply_locked.assert_not_awaited()

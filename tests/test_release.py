"""Loopback transport and Home Assistant lifecycle checks for the RC."""
import asyncio
import struct

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.york_ykf.coordinator import YorkYKFCoordinator
from custom_components.york_ykf.diagnostics import async_get_config_entry_diagnostics
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.exceptions import HomeAssistantError


@pytest.mark.asyncio
async def test_lifecycle_and_transport(hass, enable_custom_integrations, socket_enabled):
    """Real pymodbus FC03 on localhost, with delayed, lost and healthy replies."""
    records = []
    reads = []
    handlers = set()
    blocks = {
        0: [4, 3, 0x2626, 42, 45, 0, 0x0403, 0, 0, 0, 0, 38, 38],
        100: [0] * 47,
        200: [0x0712, 0x1919, 0x0505, 0x3737, 0x1616, 60, 34, 60, 40],
        210: [0x8080, 0],
    }
    fault = None

    async def gateway(reader, writer):
        nonlocal fault
        handlers.add(asyncio.current_task())
        try:
            while True:
                request = await reader.readexactly(12)
                tid, _, _, uid, fc, addr, count = struct.unpack(">HHHBBHH", request)
                records.append((fc, addr))
                if fc == 16:
                    assert addr == 0 and count == 2
                    assert await reader.readexactly(1) == bytes([4])
                    blocks[0][:2] = struct.unpack(">HH", await reader.readexactly(4))
                    writer.write(request[:4] + struct.pack(">H", 6) + request[6:])
                    continue
                if fc == 6:
                    blocks[0][addr] = count
                    if fault == "lost_ack":
                        fault = None
                        continue
                    writer.write(request)
                    continue
                assert fc == 3 and not (addr <= 10 < addr + count)
                reads.append((addr, count))
                if fault == "drop":
                    continue
                words = blocks[0][addr:addr+count] if addr < 13 else blocks[addr][:count]
                if fault == "late":
                    fault = None
                    words[4] = 49
                    await asyncio.sleep(0.85)
                payload = struct.pack(f">{count}H", *words)
                writer.write(struct.pack(">HHHBBB", tid, 0, len(payload)+3, uid, fc, len(payload)) + payload)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()
            handlers.discard(asyncio.current_task())

    async with await asyncio.start_server(gateway, "127.0.0.1", 0) as server:
        entry = MockConfigEntry(
            domain="york_ykf",
            data={"host": "127.0.0.1", "port": server.sockets[0].getsockname()[1], "slave": 1},
            options={"control_interval": 60, "telemetry_interval": 60,
                     "preview_target": True, "enable_control": True, "confirm_dhw_bit2": True},
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        try:
            for domain in ("sensor", "binary_sensor", "switch", "number", "select", "climate"):
                assert hass.states.async_all(domain)
            coordinator = hass.data["york_ykf"][entry.entry_id]
            assert isinstance(coordinator, YorkYKFCoordinator)
            assert coordinator.read_timeout == 2
            coordinator.read_timeout = 0.15
            del coordinator._block_times["plc"]
            await coordinator.async_refresh()
            assert coordinator.communication["requests_by_block"]["0:7"] == 2
            fault = "late"
            coordinator._block_times.clear()
            await coordinator.async_refresh()
            assert coordinator.ready and coordinator.data["target_temp"] == 38
            assert coordinator.communication["recovered_reads"] == 1
            fault = "drop"
            coordinator._block_times.clear()
            await coordinator.async_refresh()
            assert not coordinator.ready
            assert isinstance(coordinator.last_exception, UpdateFailed)
            diag = await async_get_config_entry_diagnostics(hass, entry)
            assert diag["communication"]["read_timeouts"] == 4
            assert diag["communication"]["errors_by_register"] == {"0": 4}
            assert "127.0.0.1" not in str(diag)
            fault = None
            await coordinator.async_refresh()
            assert coordinator.ready
            assert reads[-6:] == [(0, 7), (7, 3), (11, 2), (100, 47), (210, 2), (200, 9)]
            assert all(fc == 3 for fc, _ in records)
            coordinator.read_timeout = 2
            await coordinator.async_set_co_mode(3)
            assert reads[-1] == (0, 2)
            assert blocks[0][:2] == [6, 3]
            await coordinator.async_write_register(4, 46)
            assert reads[-1] == (4, 1)
            assert coordinator.data["dhw_setpoint"] == 46
            await coordinator.async_write_bit(0, 2, False)
            assert reads[-1] == (0, 1)
            assert blocks[0][0] == 2
            # The gateway applied the write, but the reply never arrived.
            fault = "lost_ack"
            with pytest.raises(HomeAssistantError):
                await coordinator.async_write_register(11, 40)
            assert coordinator.ready and coordinator.data["target_temp"] == 40
            assert [(fc, a) for fc, a in records if fc != 3] == [
                (16, 0), (6, 4), (6, 0), (6, 11)
            ]
            co = next(e.entity_id for e in hass.states.async_all("climate")
                      if "cool" in e.attributes["hvac_modes"])
            before = len(records)
            clicks = []
            for target in [41, 42, 43]:
                clicks.append(asyncio.create_task(hass.services.async_call(
                    "climate", "set_temperature",
                    {"entity_id": co, "temperature": target}, blocking=True
                )))
                await asyncio.sleep(0.06)
            preview = hass.states.get(co).attributes
            await asyncio.gather(*clicks)
            assert preview["temperature"] == 43 and preview["confirmed_temperature"] == 40
            assert coordinator.communication["coalesced_targets"] == 2
            assert coordinator.communication["last_target_ms"] >= 400
            assert [r for r in records[before:] if r[0] == 6] == [(6, 11)]
            assert reads[-1] == (11, 1)
            assert coordinator.data["target_temp"] == blocks[0][11] == 43
            assert coordinator.data["raw_plc_registers"][10] is None
            assert hass.states.get(co).attributes["pending_temperature"] is None
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert not coordinator.client.connected
        finally:
            await hass.config_entries.async_unload(entry.entry_id)
            if handlers:
                await asyncio.wait_for(asyncio.gather(*handlers), 3)

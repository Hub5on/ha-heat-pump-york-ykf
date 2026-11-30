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


@pytest.mark.asyncio
async def test_write_register_rejects_addresses_outside_controller_range():
    coordinator = object.__new__(YorkYKFCoordinator)
    assert await coordinator.async_write_register(-1, 1) is False
    assert await coordinator.async_write_register(13, 1) is False


@pytest.mark.asyncio
async def test_write_register_rejects_values_outside_uint16_range():
    coordinator = object.__new__(YorkYKFCoordinator)
    assert await coordinator.async_write_register(0, -1) is False
    assert await coordinator.async_write_register(0, 0x10000) is False


@pytest.mark.asyncio
async def test_write_bit_rejects_invalid_address_or_bit():
    coordinator = object.__new__(YorkYKFCoordinator)
    assert await coordinator.async_write_bit(-1, 0, True) is False
    assert await coordinator.async_write_bit(13, 0, True) is False
    assert await coordinator.async_write_bit(0, -1, True) is False
    assert await coordinator.async_write_bit(0, 16, True) is False


@pytest.mark.asyncio
async def test_write_byte_rejects_invalid_arguments():
    coordinator = object.__new__(YorkYKFCoordinator)
    assert await coordinator.async_write_byte(-1, 0, 1) is False
    assert await coordinator.async_write_byte(13, 0, 1) is False
    assert await coordinator.async_write_byte(0, 4, 1) is False
    assert await coordinator.async_write_byte(0, 0, -1) is False
    assert await coordinator.async_write_byte(0, 0, 256) is False

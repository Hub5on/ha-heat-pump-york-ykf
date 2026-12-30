"""Configuration and explicit control opt-in."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from pymodbus.client import AsyncModbusTcpClient

from .const import DOMAIN, DEFAULT_PORT, DEFAULT_SLAVE, CONF_SLAVE, POLL_OPTIONS, poll_intervals

STEP_USER_DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_HOST): vol.All(str, vol.Strip, vol.Length(min=1)),
    vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
    vol.Optional(CONF_SLAVE, default=DEFAULT_SLAVE): vol.All(vol.Coerce(int), vol.Range(min=1, max=247)),
})


async def validate_connection(data):
    client = AsyncModbusTcpClient(host=data[CONF_HOST], port=data[CONF_PORT], timeout=3, retries=0)
    try:
        if not await client.connect():
            return False
        for address, count in ((0, 7), (7, 3), (11, 2), (100, 47), (200, 9), (210, 2)):
            result = await client.read_holding_registers(address=address, count=count, device_id=data[CONF_SLAVE])
            if result.isError() or len(getattr(result, "registers", [])) != count:
                return False
            if address == 200 and result.registers[0] >> 8 != 0x07:
                return False
        return True
    except Exception:
        return False
    finally:
        client.close()


class YorkYKFConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            user_input = STEP_USER_DATA_SCHEMA(user_input)
            user_input[CONF_HOST] = user_input[CONF_HOST].lower()
            await self.async_set_unique_id(f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}:{user_input[CONF_SLAVE]}")
            self._abort_if_unique_id_configured()
            for entry in self._async_current_entries():
                if (entry.data[CONF_HOST].strip().lower(), entry.data.get(CONF_PORT, DEFAULT_PORT), entry.data.get(CONF_SLAVE, DEFAULT_SLAVE)) == (user_input[CONF_HOST], user_input[CONF_PORT], user_input[CONF_SLAVE]):
                    return self.async_abort(reason="already_configured")
            if await validate_connection(user_input):
                return self.async_create_entry(title=f"York YKF ({user_input[CONF_HOST]})", data=user_input)
            errors["base"] = "cannot_connect"
        return self.async_show_form(step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return YorkYKFOptionsFlow()


class YorkYKFOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required("enable_control", default=self.config_entry.options.get("enable_control", False)): bool,
            vol.Required("confirm_dhw_bit2", default=self.config_entry.options.get("confirm_dhw_bit2", False)): bool,
            vol.Required("short_poll", default=self.config_entry.options.get("short_poll", True)): bool,
            vol.Required("preview_target", default=self.config_entry.options.get("preview_target", False)): bool,
            vol.Required("read_timeout", default=self.config_entry.options.get("read_timeout", 2)):
                vol.All(vol.Coerce(int), vol.Range(min=1, max=5)),
            vol.Required("show_unverified_t1", default=self.config_entry.options.get("show_unverified_t1", False)): bool,
            **{
                vol.Required(key, default=poll_intervals(self.config_entry.options)[key]):
                    vol.All(vol.Coerce(int), vol.Range(min=low, max=high))
                for key, (_, low, high) in POLL_OPTIONS.items()
            },
        }))

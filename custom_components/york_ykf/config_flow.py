import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN, DEFAULT_PORT, DEFAULT_SLAVE, CONF_SLAVE

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
        vol.Optional(CONF_SLAVE, default=DEFAULT_SLAVE): int,
    }
)

class YorkYKFConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow dla York YKF."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> FlowResult:
        """Pierwszy krok konfiguracji."""
        errors = {}

        if user_input is not None:
            # Tu później dodamy test połączenia
            return self.async_create_entry(
                title=f"York YKF ({user_input[CONF_HOST]})",
                data=user_input
            )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors
        )
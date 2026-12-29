"""Set up a generator using entities already present in Home Assistant."""

from dataclasses import asdict

try:
    import probatio as vol
except ImportError:  # Home Assistant versions using voluptuous
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import DOMAIN
from .engine import FUELS, Settings


def entity(domains, *, multiple=False):
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain=domains, multiple=multiple)
    )


def number(low, high, step=1):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low, max=high, step=step, mode=selector.NumberSelectorMode.BOX
        )
    )


SWITCHES = ["binary_sensor", "input_boolean", "switch"]
INPUTS = vol.Schema({
    vol.Required("name", default="Generator"): str,
    vol.Required("signal"): entity([*SWITCHES, "sensor"]),
    vol.Required("threshold", default=0): number(0, 10000, 0.1),
    vol.Optional("grid"): entity(SWITCHES),
    vol.Optional("discharge"): entity("sensor"),
    vol.Optional("soc"): entity("sensor"),
    vol.Optional("frequency"): entity("sensor"),
    vol.Optional("power"): entity("sensor"),
    vol.Optional("source"): entity(["sensor", "select", "input_select"]),
    vol.Optional("notify"): entity("notify", multiple=True),
})


class GeneratorFlow(ConfigFlow, domain=DOMAIN):
    """One entry per engine signal."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        return self._form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return self._form("reconfigure", user_input, self._get_reconfigure_entry())

    def _form(self, step, data, entry=None):
        errors = {}
        if data is not None:
            if not data["name"].strip():
                errors["name"] = "empty_name"
            if data.get("source") and not data.get("power"):
                errors["source"] = "needs_power"
            if data.get("discharge") and not data.get("grid"):
                errors["discharge"] = "needs_grid"
            if not errors:
                self._async_abort_entries_match({"signal": data["signal"]})
                title = data["name"].strip()
                if entry:
                    return self.async_update_reload_and_abort(entry, title=title, data=data)
                return self.async_create_entry(title=title, data=data)
        defaults = data if data is not None else (entry.data if entry else {})
        return self.async_show_form(
            step_id=step, errors=errors,
            data_schema=self.add_suggested_values_to_schema(INPUTS, defaults),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return GeneratorOptions()


class GeneratorOptions(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            first, second = user_input["first"], user_input["second"]
            if second and (not first or second <= first):
                errors["second"] = "after_first"
            if user_input["calibrate_gas"]:
                if user_input["fuel"] != "natural_gas" or not self.config_entry.data.get("power"):
                    errors["calibrate_gas"] = "gas_needs_power"
            elif user_input["fuel"] != "off" and not user_input["fuel_rate"]:
                errors["fuel_rate"] = "needs_rate"
            if not errors:
                return self.async_create_entry(data=user_input)
        defaults = asdict(Settings()) | dict(self.config_entry.options)
        ranges = {
            "warmup": (0, 30), "cooldown": (0, 30), "gap": (0, 60),
            "first": (0, 1440), "second": (0, 1440),
            "mains_delay": (1, 1440), "discharge_delay": (1, 1440),
            "oil_interval": (1, 10000), "plug_interval": (1, 10000),
            "max_span": (0, 50, 0.1),
            "rated_watts": (0, 10000000), "overload_percent": (1, 200),
            "overload_seconds": (0, 3600),
            "fuel_rate": (0, 10000, 0.001), "fuel_price": (0, 100000, 0.001),
        }
        fields = {
            vol.Required(key, default=defaults[key]): number(*limits)
            for key, limits in ranges.items()
            if not key.startswith("fuel_")
        }
        fields[vol.Required("fuel", default=defaults["fuel"])] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=list(FUELS), translation_key="fuel")
        )
        fields[vol.Required("calibrate_gas", default=defaults["calibrate_gas"])] = (
            selector.BooleanSelector()
        )
        for key in ("fuel_rate", "fuel_price"):
            fields[vol.Required(key, default=defaults[key])] = number(*ranges[key])
        return self.async_show_form(
            step_id="init", errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input or {}),
        )

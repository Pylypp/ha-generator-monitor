"""Local, read-only monitoring for backup generators."""

from datetime import timedelta
import logging
from math import isfinite
from pathlib import Path

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event, async_track_time_change, async_track_time_interval,
)
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import PowerConverter

from .const import DOMAIN, EVENT_ALERT, SOURCES
from .engine import Monitor, Settings
from .messages import message

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER)
CARD_URL = "/generator_monitor/generator-monitor-card.js"


async def async_setup(hass: HomeAssistant, config) -> bool:
    """Serve only the bundled module. Do not rewrite any Lovelace dashboard."""
    async_register_platform_entity_service(
        hass, DOMAIN, "calibrate_gas", entity_domain="sensor", func="async_calibrate_gas",
        schema={
            vol.Required("start"): vol.Coerce(float),
            vol.Required("volume"): vol.Coerce(float),
            vol.Optional("other", default=0): vol.Coerce(float),
            vol.Optional("exclude", default=False): bool,
        },
    )
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url

        path = Path(__file__).with_name("generator-monitor-card.js")
        await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), False)])
        add_extra_js_url(hass, CARD_URL)
    return True


def _storage(hass, entry):
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", atomic_writes=True)


class Runtime:
    """Manage one meter. No connection to the generator or inverter is required."""

    def __init__(self, hass, entry, store, saved):
        self.hass = hass
        self.entry = entry
        self.store = store
        self.monitor = Monitor(Settings(**entry.options), saved, dt_util.get_default_time_zone())
        self.signal = f"{DOMAIN}_{entry.entry_id}"
        self._last_save = 0
        self._saved = saved

    def state(self, key):
        if not (entity_id := self.entry.data.get(key)):
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unavailable", "unknown"):
            return None
        return state.state

    def numeric(self, key):
        try:
            value = float(self.state(key))
        except (ValueError, TypeError):
            return None
        return value if isfinite(value) else None

    def running(self):
        signal = self.state("signal")
        if signal in ("on", "off"):
            return signal == "on"
        value = self.numeric("signal")
        return None if value is None else value > self.entry.data["threshold"]

    @property
    def power(self):
        if "source" in self.entry.data:
            source = self.state("source")
            if source == "Grid":
                return 0
            if source != "Generator":
                return None
        value = self.numeric("power")
        if value is None:
            return None
        state = self.hass.states.get(self.entry.data["power"])
        unit = state.attributes.get("unit_of_measurement", "W")
        if unit not in PowerConverter.VALID_UNITS:
            return None
        return PowerConverter.convert(value, unit, "W")

    @callback
    def refresh(self, _event=None, *, force_save=False):
        now = dt_util.utcnow().timestamp()
        engine = self.monitor
        previous = engine.running
        previous_sent = tuple(engine.meter.sent)
        previous_cycle = engine.meter.in_cycle
        grid = {"on": True, "off": False}.get(self.state("grid"))
        frequency = self.numeric("frequency")
        alerts = engine.update(
            now, self.running(), grid, self.numeric("discharge"), frequency, self.power,
        )
        changed = (
            previous != engine.running
            or previous_cycle != engine.meter.in_cycle
            or previous_sent != tuple(engine.meter.sent)
        )
        if force_save or alerts or changed or now - self._last_save >= 60:
            snapshot = engine.snapshot()
            if snapshot != self._saved:
                self.store.async_delay_save(engine.snapshot, 1)
                self._saved = snapshot
            self._last_save = now
        async_dispatcher_send(self.hass, self.signal)
        for kind in alerts:
            data = {
                "entry_id": self.entry.entry_id,
                "name": self.entry.title,
                "kind": kind,
                "minutes": int(engine.meter.run / 60),
                "hours": round(engine.meter.hours, 2),
                "soc": self.numeric("soc"),
                "frequency": frequency,
                "watts": engine.power,
                "load_percent": engine.load,
                "rated_watts": engine.settings.rated_watts,
            }
            self.hass.bus.async_fire(EVENT_ALERT, data)
            if targets := self.entry.data.get("notify"):
                self.entry.async_create_task(
                    self.hass, self._notify(targets, data), f"{DOMAIN} {kind}"
                )

    async def _notify(self, targets, data):
        text = message(self.hass.config.language, data)
        for target in targets:
            try:
                await self.hass.services.async_call(
                    "notify", "send_message", {"message": text},
                    target={"entity_id": target}, blocking=True,
                )
            except HomeAssistantError:
                _LOGGER.exception("Could not deliver %s to %s", data["kind"], target)

    @callback
    def tick(self, _now):
        # Input changes wake an idle monitor; only an active or ending run needs ticks.
        if self.monitor.meter.in_cycle and (
            self.monitor.running or self.monitor.meter.stopped is not None
        ):
            self.refresh()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    store = _storage(hass, entry)
    runtime = entry.runtime_data = Runtime(hass, entry, store, await store.async_load())
    sources = {entry.data[key] for key in SOURCES if key in entry.data}
    entry.async_on_unload(async_track_state_change_event(hass, sources, runtime.refresh))
    entry.async_on_unload(async_track_time_interval(hass, runtime.tick, timedelta(seconds=10)))
    entry.async_on_unload(
        async_track_time_change(hass, runtime.refresh, hour=0, minute=0, second=0)
    )
    runtime.refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    runtime = entry.runtime_data
    await runtime.store.async_save(runtime.monitor.snapshot())
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await _storage(hass, entry).async_remove()

"""Expose runtime, maintenance history and optional generator telemetry."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfFrequency, UnitOfPower, UnitOfTime
from homeassistant.util import dt as dt_util

from .entity import GeneratorEntity

PARALLEL_UPDATES = 0


def timestamp(seconds):
    return dt_util.utc_from_timestamp(seconds) if seconds is not None else None


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = entry.runtime_data
    monitor = runtime.monitor
    meter = monitor.meter
    duration = SensorDeviceClass.DURATION
    date = SensorDeviceClass.TIMESTAMP
    entities = [
        Reading(entry, "total", "counter", lambda: round(meter.hours, 3), duration, UnitOfTime.HOURS),
        Reading(entry, "run", "timer-outline", lambda: int(meter.run / 60), duration, UnitOfTime.MINUTES),
        Reading(entry, "last_start", "clock-start", lambda: timestamp(meter.started), date),
    ]
    for part, icon in (("oil", "oil"), ("plug", "flash")):
        entities.extend([
            Reading(entry, f"{part}_left", icon,
                    lambda p=part: round(max(0, monitor.remaining(p)), 2), duration, UnitOfTime.HOURS),
            Reading(entry, f"{part}_date", "calendar-check",
                    lambda p=part: timestamp(getattr(meter, f"{p}_date")), date),
        ])
    if "frequency" in entry.data:
        entities.append(Reading(entry, "span", "waveform", lambda: monitor.span,
                                SensorDeviceClass.FREQUENCY, UnitOfFrequency.HERTZ))
    if "power" in entry.data:
        entities.append(Reading(entry, "power", "engine", lambda: runtime.power,
                                SensorDeviceClass.POWER, UnitOfPower.WATT))
    async_add_entities(entities)


class Reading(GeneratorEntity, SensorEntity):
    def __init__(self, entry, key, icon, getter, device_class, unit=None):
        super().__init__(entry, key, icon)
        self._getter = getter
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if key in ("span", "power"):
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "total":
            self._attr_state_class = SensorStateClass.TOTAL

    @property
    def native_value(self):
        return self._getter()

"""Expose runtime, maintenance history and optional generator telemetry."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfFrequency, UnitOfPower, UnitOfTime
from homeassistant.util import dt as dt_util

from .entity import GeneratorEntity

PARALLEL_UPDATES = 0


def timestamp(seconds):
    return dt_util.utc_from_timestamp(seconds) if seconds is not None else None


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = entry.runtime_data
    monitor = runtime.monitor
    meter = monitor.meter
    settings = monitor.settings
    duration = SensorDeviceClass.DURATION
    date = SensorDeviceClass.TIMESTAMP
    entities = [
        Reading(entry, "total", "counter", lambda: round(meter.hours, 3), duration, UnitOfTime.HOURS),
        Reading(entry, "run", "timer-outline", lambda: int(meter.run / 60), duration, UnitOfTime.MINUTES),
        Reading(entry, "last_start", "clock-start", lambda: timestamp(meter.started), date),
        Reading(entry, "starts", "history", lambda: meter.starts),
        Reading(entry, "services", "wrench-clock", lambda: len(meter.services)),
    ]
    for period in ("day", "month", "year"):
        entities.append(Reading(
            entry, f"starts_{period}", "calendar-start",
            lambda p=period: meter.periods[p]["count"],
        ))
    for part, icon in (("oil", "oil"), ("plug", "flash")):
        entities.extend([
            Reading(entry, f"{part}_left", icon,
                    lambda p=part: round(max(0, monitor.remaining(p)), 2), duration, UnitOfTime.HOURS),
            Reading(entry, f"{part}_date", "calendar-check",
                    lambda p=part: timestamp(getattr(meter, f"{p}_date")), date),
        ])
    if "frequency" in entry.data:
        entities.append(Reading(entry, "frequency", "sine-wave", lambda: runtime.numeric("frequency"),
                                SensorDeviceClass.FREQUENCY, UnitOfFrequency.HERTZ))
        entities.append(Reading(entry, "span", "waveform", lambda: monitor.span,
                                SensorDeviceClass.FREQUENCY, UnitOfFrequency.HERTZ))
    if "power" in entry.data:
        power, energy = SensorDeviceClass.POWER, SensorDeviceClass.ENERGY
        watt, kwh = UnitOfPower.WATT, UnitOfEnergy.KILO_WATT_HOUR
        entities.extend([
            Reading(entry, "power", "engine", lambda: runtime.power, power, watt),
            Reading(entry, "average", "chart-line", lambda: monitor.average, power, watt),
            Reading(entry, "peak", "chart-bell-curve", lambda: meter.peak, power, watt),
            Reading(entry, "energy", "lightning-bolt", lambda: round(meter.energy, 5), energy, kwh),
            Reading(entry, "run_energy", "lightning-bolt-outline",
                    lambda: round(meter.run_energy, 5) if meter.measured_seconds else None,
                    energy, kwh),
        ])
        if settings.rated_watts:
            entities.append(Reading(
                entry, "load", "gauge",
                lambda: round(monitor.load, 1) if monitor.load is not None else None,
                unit=PERCENTAGE,
            ))
    if settings.fuel != "off":
        unit = "m³" if settings.fuel == "natural_gas" else "L"
        for key, attr in (("fuel", "fuel_totals"), ("run_fuel", "run_fuels")):
            entities.append(Reading(
                entry, key, "gas-station", lambda a=attr: round(
                    getattr(meter, a).get(settings.fuel, {}).get("quantity", 0), 3
                ), unit=unit,
            ))
            if settings.fuel_price:
                entities.append(Reading(
                    entry, f"{key}_cost", "cash", lambda a=attr: round(
                        getattr(meter, a).get(settings.fuel, {}).get("cost", 0), 2
                    ), SensorDeviceClass.MONETARY, hass.config.currency,
                ))
    async_add_entities(entities)


class Reading(GeneratorEntity, SensorEntity):
    def __init__(self, entry, key, icon, getter, device_class=None, unit=None):
        super().__init__(entry, key, icon)
        self._getter = getter
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if key in ("span", "frequency", "power", "load"):
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key in ("total", "energy"):
            self._attr_state_class = SensorStateClass.TOTAL

    @property
    def extra_state_attributes(self):
        attrs = super().extra_state_attributes
        m, s = self.monitor.meter, self.monitor.settings
        if self.key == "starts":
            attrs["runs"] = list(m.history)
        elif self.key == "services":
            attrs["records"] = list(m.services)
        elif self.key == "total":
            attrs.update(name=self.runtime.entry.title, oil_interval=s.oil_interval,
                         plug_interval=s.plug_interval, rated_watts=s.rated_watts,
                         overload_percent=s.overload_percent, fuel=s.fuel)
        return attrs

    @property
    def native_value(self):
        return self._getter()

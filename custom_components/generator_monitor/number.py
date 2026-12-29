"""Import existing meter readings or correct a missed run."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.exceptions import HomeAssistantError

from .entity import GeneratorEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        MeterReading(entry, "meter", "counter"),
        MeterReading(entry, "oil_hours", "oil"),
        MeterReading(entry, "plug_hours", "flash"),
    ])


class MeterReading(GeneratorEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 1000000
    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = UnitOfTime.HOURS

    @property
    def native_value(self):
        meter = self.monitor.meter
        return round(meter.hours if self.key == "meter" else getattr(meter, self.key), 2)

    async def async_set_native_value(self, value):
        self.runtime.refresh()
        meter = self.monitor.meter
        if self.key == "meter":
            if value < max(meter.oil_hours, meter.plug_hours):
                raise HomeAssistantError("Correct the service readings before lowering the meter")
            meter.seconds = value * 3600
        else:
            if value > round(meter.hours, 2):
                raise HomeAssistantError("Service reading cannot exceed the current meter")
            setattr(meter, self.key, value)
            setattr(meter, self.key.replace("_hours", "_date"), None)
        self.runtime.refresh(force_save=True)

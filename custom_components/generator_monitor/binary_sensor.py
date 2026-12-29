"""Engine status and service flags."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import GeneratorEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    entities = [
        Status(entry, "running", "engine"),
        Status(entry, "oil_due", "oil"),
        Status(entry, "plug_due", "flash-alert"),
    ]
    if "frequency" in entry.data and entry.runtime_data.monitor.settings.max_span:
        entities.append(Status(entry, "unstable", "sine-wave"))
    if "power" in entry.data and entry.runtime_data.monitor.settings.rated_watts:
        entities.append(Status(entry, "overload", "alert"))
    async_add_entities(entities)


class Status(GeneratorEntity, BinarySensorEntity):
    def __init__(self, entry, key, icon):
        super().__init__(entry, key, icon)
        self._attr_device_class = (
            BinarySensorDeviceClass.RUNNING if key == "running" else BinarySensorDeviceClass.PROBLEM
        )

    @property
    def is_on(self):
        if self.key == "running":
            return self.monitor.running
        if self.key == "unstable":
            return self.monitor.unstable
        if self.key == "overload":
            return self.monitor.overloaded
        return self.monitor.remaining(self.key.removesuffix("_due")) <= 0

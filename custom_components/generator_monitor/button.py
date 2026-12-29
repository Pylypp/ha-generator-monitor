"""These buttons only record completed maintenance; they never actuate hardware."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .entity import GeneratorEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        RecordService(entry, "oil", "oil"),
        RecordService(entry, "plug", "flash"),
    ])


class RecordService(GeneratorEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self):
        self.runtime.refresh()
        self.monitor.service(self.key, dt_util.utcnow().timestamp())
        self.runtime.refresh(force_save=True)

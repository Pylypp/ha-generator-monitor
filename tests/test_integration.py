"""Exercise the real config flow, HA entity platforms, notifications and storage."""

from datetime import timedelta

import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryState, SOURCE_USER
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.generator_monitor.const import DOMAIN, EVENT_ALERT
from custom_components.generator_monitor import CARD_URL

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("enable_custom_integrations")]


async def setup(hass, **params):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert flow["type"] == FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"name": "Backup", "signal": "sensor.hz", "threshold": 5, **params}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state == ConfigEntryState.LOADED
    return entry


def entity(hass, entry, platform, key):
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    assert entity_id
    return hass.states.get(entity_id)


async def test_platforms_and_power_switching(hass):
    hass.states.async_set("sensor.hz", "51.5")
    hass.states.async_set("sensor.ac", "2914")
    hass.states.async_set("sensor.selected", "Generator")
    entry = await setup(hass, frequency="sensor.hz", power="sensor.ac", source="sensor.selected")
    assert entity(hass, entry, "binary_sensor", "running").state == "on"
    assert float(entity(hass, entry, "sensor", "power").state) == 2914
    hass.states.async_set("sensor.ac", "3.015", {"unit_of_measurement": "kW"})
    await hass.async_block_till_done()
    assert float(entity(hass, entry, "sensor", "power").state) == pytest.approx(3015)
    hass.states.async_set("sensor.ac", "30", {"unit_of_measurement": "kWh"})
    await hass.async_block_till_done()
    assert entity(hass, entry, "sensor", "power").state == "unknown"
    hass.states.async_set("sensor.selected", "Grid")
    await hass.async_block_till_done()
    assert entity(hass, entry, "sensor", "power").state == "0"
    assert entity(hass, entry, "binary_sensor", "running").state == "on"
    hass.states.async_set("sensor.selected", "unknown")
    hass.states.async_set("sensor.hz", "unavailable")
    await hass.async_block_till_done()
    assert entity(hass, entry, "sensor", "power").state == "unknown"
    assert entity(hass, entry, "binary_sensor", "running").state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_meter_controls_and_reload(hass):
    hass.states.async_set("input_boolean.engine", "off")
    entry = await setup(hass, signal="input_boolean.engine")
    meter = entity(hass, entry, "number", "meter")
    await hass.services.async_call(
        "number", "set_value", {"entity_id": meter.entity_id, "value": 502}, blocking=True
    )
    assert entity(hass, entry, "binary_sensor", "oil_due").state == "on"
    oil = entity(hass, entry, "button", "oil")
    await hass.services.async_call("button", "press", {"entity_id": oil.entity_id}, blocking=True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(entity(hass, entry, "sensor", "total").state) == 502
    assert float(entity(hass, entry, "sensor", "oil_left").state) == 100
    assert entity(hass, entry, "binary_sensor", "oil_due").state == "off"
    assert entity(hass, entry, "binary_sensor", "plug_due").state == "on"
    record = entity(hass, entry, "sensor", "services").attributes["records"][0]
    assert record["hours"] == 502 and record["part"] == "oil"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_alert_uses_selected_notify_entity_only(hass, freezer):
    hass.states.async_set("sensor.hz", "49")
    hass.states.async_set("binary_sensor.mains", "off")
    hass.states.async_set("sensor.discharge", "420")
    entry = await setup(hass, grid="binary_sensor.mains", discharge="sensor.discharge",
                        notify=["notify.test"])
    calls = async_mock_service(hass, "notify", "send_message")
    alerts = []

    @callback
    def capture(event):
        alerts.append(event.data)

    unsubscribe = hass.bus.async_listen(EVENT_ALERT, capture)
    for seconds in (300, 10, 60):
        freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        if seconds == 300:
            assert not calls
    assert [event["kind"] for event in alerts] == ["discharge"]
    assert len(calls) == 1 and calls[0].data["entity_id"] == "notify.test"
    unsubscribe()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_options_and_duplicate_signal(hass):
    entry = await setup(hass)
    other = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        other["flow_id"], {"name": "Duplicate", "signal": "sensor.hz", "threshold": 0}
    )
    assert result["reason"] == "already_configured"
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    options = {key.schema: key.default() for key in flow["data_schema"].schema}
    options["second"] = 100
    invalid = await hass.config_entries.options.async_configure(flow["flow_id"], options)
    assert invalid["errors"] == {"second": "after_first"}
    options["second"] = 290
    await hass.config_entries.options.async_configure(flow["flow_id"], options)
    await hass.async_block_till_done()
    assert entry.runtime_data.monitor.settings.second == 290
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reconfigure_removes_optional_input(hass):
    entry = await setup(hass, frequency="sensor.hz")
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"name": "New name", "signal": "sensor.hz", "threshold": 10}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.title == "New name" and "frequency" not in entry.data
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_two_generators_have_independent_meters(hass, freezer):
    hass.states.async_set("sensor.hz", "50")
    hass.states.async_set("binary_sensor.second", "off")
    a = await setup(hass)
    b = await setup(hass, name="Second", signal="binary_sensor.second")
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert entity(hass, a, "sensor", "run").state == "5"
    assert entity(hass, b, "sensor", "run").state == "0"
    assert await hass.config_entries.async_unload(a.entry_id)
    assert await hass.config_entries.async_unload(b.entry_id)


async def test_card_registered_once_with_frontend(hass):
    changes = []
    modules = frontend.UrlManager(lambda action, url: changes.append((action, url)), [])
    hass.data[frontend.DATA_EXTRA_MODULE_URL] = modules
    hass.config.components.add("frontend")
    entry = await setup(hass)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert changes == [("added", CARD_URL)]
    assert CARD_URL in modules.urls
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_energy_overload_fuel_and_dashboard_metadata(hass, freezer):
    hass.states.async_set("sensor.hz", "50")
    hass.states.async_set("sensor.ac", "2.5", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.selected", "Generator")
    entry = await setup(hass, frequency="sensor.hz", power="sensor.ac",
                        source="sensor.selected", notify=["notify.test"])
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    options = {key.schema: key.default() for key in flow["data_schema"].schema}
    options.update(rated_watts=2000, fuel="natural_gas", fuel_price=8)
    invalid = await hass.config_entries.options.async_configure(flow["flow_id"], options)
    assert invalid["errors"] == {"fuel_rate": "needs_rate"}
    options["fuel_rate"] = 1.2
    await hass.config_entries.options.async_configure(flow["flow_id"], options)
    await hass.async_block_till_done()

    def sensor(key):
        return entity(hass, entry, "sensor", key)

    assert sensor("total").attributes["generator_monitor"] == entry.entry_id
    assert sensor("total").attributes["rated_watts"] == 2000
    assert sensor("load").attributes["metric"] == "load"
    assert float(sensor("load").state) == 125
    assert entity(hass, entry, "binary_sensor", "overload").state == "on"
    calls = async_mock_service(hass, "notify", "send_message")
    freezer.tick(timedelta(minutes=30))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert len(calls) == 1 and "125.0%" in calls[0].data["message"]
    hass.states.async_set("sensor.selected", "Grid")
    await hass.async_block_till_done()
    assert float(sensor("load").state) == 0
    freezer.tick(timedelta(minutes=30))
    hass.states.async_set("sensor.hz", "0")
    await hass.async_block_till_done()
    assert float(sensor("average").state) == 1250
    assert float(sensor("peak").state) == 2500
    assert float(sensor("energy").state) == float(sensor("run_energy").state) == 1.25
    assert sensor("energy").attributes["state_class"] == "total"
    assert float(sensor("run_fuel").state) == 1.2
    assert sensor("run_fuel").attributes["unit_of_measurement"] == "m³"
    assert float(sensor("fuel_cost").state) == 9.6
    assert sensor("fuel_cost").attributes["unit_of_measurement"] == hass.config.currency
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(sensor("energy").state) == 1.25
    assert float(sensor("fuel").state) == 1.2
    assert sensor("starts").attributes["runs"][0]["kwh"] == 1.25
    assert sensor("starts_year").state == "1"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_calibrate_from_run_log_action_and_reload(hass, freezer):
    hass.states.async_set("sensor.hz", "0")
    hass.states.async_set("sensor.ac", "3000")
    entry = await setup(hass, power="sensor.ac")
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    options = {key.schema: key.default() for key in flow["data_schema"].schema}
    options.update(calibrate_gas=True, fuel="diesel", fuel_price=8)
    invalid = await hass.config_entries.options.async_configure(flow["flow_id"], options)
    assert invalid["errors"]["calibrate_gas"] == "gas_needs_power"
    options["fuel"] = "natural_gas"
    await hass.config_entries.options.async_configure(flow["flow_id"], options)
    await hass.async_block_till_done()

    def sensor(key):
        return entity(hass, entry, "sensor", key)

    hass.states.async_set("sensor.hz", "50")
    await hass.async_block_till_done()
    assert sensor("gas_rate").state == "unknown"
    freezer.tick(timedelta(hours=1))
    hass.states.async_set("sensor.hz", "0")
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    start = sensor("starts").attributes["runs"][0]["start"]
    assert sensor("gas_samples").attributes["eligible"] == [start]

    async def record(target="starts", **kwargs):
        await hass.services.async_call(
            DOMAIN, "calibrate_gas",
            {"entity_id": sensor(target).entity_id, "start": start, "volume": 1.5,
             "other": 0.2, **kwargs}, blocking=True,
        )
        await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError):
        await record("total")
    with pytest.raises(ServiceValidationError):
        await record(other=1.5)
    await record(exclude=True)
    assert sensor("gas_samples").state == "0"
    await record()
    assert sensor("gas_samples").state == "1"
    assert sensor("gas_samples").attributes["low_kw"] == 3
    assert len(sensor("gas_samples").attributes["samples"]) == 1
    assert sensor("fuel").state == "unknown"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.hz", "50")
    await hass.async_block_till_done()
    assert float(sensor("gas_rate").state) == pytest.approx(1.3)
    freezer.tick(timedelta(minutes=30))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert float(sensor("run_fuel").state) == pytest.approx(0.65)
    assert float(sensor("run_fuel_cost").state) == pytest.approx(5.2)
    assert await hass.config_entries.async_unload(entry.entry_id)

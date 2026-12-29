"""Energy and fuel accounting, calendars and overload warning boundaries."""

from datetime import datetime, timedelta, timezone
import json

import pytest

from custom_components.generator_monitor.engine import HISTORY_LIMIT, Monitor, Settings
from custom_components.generator_monitor.messages import message


def test_power_intervals_pause_during_a_gap_and_use_time_weighted_average():
    m = Monitor(Settings())
    m.update(0, True, power=3000)
    m.update(900, True, power=1000)
    m.update(3600, False, power=5000)
    m.update(3639, True, power=None)
    m.update(3900, True, power=0)
    m.update(4200, False)
    assert m.meter.energy == 1.5
    assert m.meter.measured_seconds == 3900
    assert m.average == 1384.6
    assert m.meter.peak == 3000
    assert m.meter.starts == 1
    m.update(4800, False)
    assert not m.meter.history
    m.update(4801, True, power=200)
    assert m.meter.history == [{
        "start": 0, "end": 4200, "seconds": 4161, "measured_seconds": 3900,
        "kwh": 1.5, "average_w": 1384.6, "peak_w": 3000, "fuels": {},
    }]
    assert m.meter.run_energy == 0
    assert m.meter.energy == 1.5
    assert m.meter.starts == 2
    assert m.meter.peak == 200


def test_reload_and_negative_or_missing_power():
    m = Monitor(Settings())
    m.update(0, True, power=2000)
    m.update(1800, True, power=5000)
    restored = Monitor(Settings(), json.loads(json.dumps(m.snapshot())))
    restored.update(5400, True, power=-500)
    restored.update(9000, None)
    restored.update(10000, False)
    restored.update(10601, False)
    assert restored.meter.energy == 1
    assert restored.meter.history[0]["measured_seconds"] == 5400
    assert restored.meter.history[0]["seconds"] == 5400
    assert restored.meter.starts == 1
    restored.update(11000, True)
    restored.update(11100, False)
    restored.update(11800, False)
    assert restored.meter.history[0]["kwh"] is None


def test_old_meter_keeps_service_and_runtime_without_inventing_energy():
    saved = {"seconds": 72000, "run": 60, "in_cycle": True,
             "started": 1, "oil_hours": 7, "sent": ["mains"]}
    m = Monitor(Settings(), saved)
    m.update(6000, True, grid=True, power=2000)
    assert m.meter.hours == 20
    assert m.remaining("oil") == 87
    assert m.meter.energy == 0 and m.average is None
    assert m.meter.sent == ["mains"]


def test_per_fuel_ledgers_and_no_retroactive_price_change():
    m = Monitor(Settings(fuel="petrol", fuel_rate=2, fuel_price=1.5, warmup=5))
    m.update(0, True)
    m.update(3300, True)
    m = Monitor(Settings(fuel="petrol", fuel_rate=2, fuel_price=2), m.snapshot())
    m.update(3300, True)
    m.update(5100, True)
    m = Monitor(Settings(fuel="natural_gas", fuel_rate=1.2, fuel_price=8, cooldown=5), m.snapshot())
    m.update(5100, True)
    m.update(8400, False)
    m.update(9100, False)
    assert not m.meter.run_fuels
    assert m.meter.history[0]["fuels"] == {
        "petrol": {"quantity": 3, "cost": 5},
        "natural_gas": {"quantity": 1.2, "cost": 9.6},
    }
    assert m.meter.fuel_totals["natural_gas"]["quantity"] == pytest.approx(1.2)
    assert m.meter.history[0]["seconds"] == 9000
    assert m.meter.history[0]["kwh"] is None


def test_load_threshold_delay_dropouts_and_rearming():
    m = Monitor(Settings(rated_watts=4000, overload_percent=90, overload_seconds=30))
    assert m.update(0, True, power=3600) == [] and not m.overloaded
    assert m.update(1, True, power=3800) == [] and m.overloaded
    assert m.update(30, True) == [] and m.overloaded is None
    assert m.update(31, True, power=3800) == []
    assert m.update(61, True, power=3800) == ["overload"]
    assert m.load == 95
    assert m.update(130, True, power=3800) == []
    m.update(150, True, power=0)
    m.update(180, True, power=4200)
    assert m.update(210, True, power=4200) == ["overload"]
    assert m.load == 105
    assert not Monitor(Settings()).update(0, True, power=4200)


@pytest.mark.parametrize("language", ["en", "uk", "ru"])
def test_overload_message(language):
    data = dict(name="Backup", kind="overload", minutes=5, watts=4200,
                rated_watts=4000, load_percent=105, soc=None)
    assert "4200 / 4000 W (105.0%)" in message(language, data)


def test_calendar_counts_local_start_not_end_and_limits_both_logs():
    tz = timezone(timedelta(hours=2))
    now = datetime(2026, 12, 31, 23, 59, tzinfo=tz).timestamp()
    m = Monitor(Settings(gap=0), tz=tz)
    m.update(now, True)
    m.update(now + 60, True)
    assert all(counter["count"] == 0 for counter in m.meter.periods.values())
    m.update(now + 120, False)
    for i in range(HISTORY_LIMIT + 1):
        start = now + 130 + i * 60
        m.update(start, True)
        m.service("oil", start + 1)
        m.update(start + 5, False)
        m.update(start + 6, False)
    assert all(counter["count"] == HISTORY_LIMIT + 1 for counter in m.meter.periods.values())
    assert m.meter.starts == HISTORY_LIMIT + 2
    assert len(m.meter.history) == len(m.meter.services) == HISTORY_LIMIT
    assert m.meter.history[0]["start"] == start
    assert m.meter.services[0]["time"] == start + 1

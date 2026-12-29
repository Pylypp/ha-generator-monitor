"""Clock-driven scenarios: no actual hardware, network or wall-clock waits."""

import pytest

from custom_components.generator_monitor.engine import Monitor, Settings
from custom_components.generator_monitor.messages import message


def test_cooling_and_signal_gap_preserve_cycle_but_not_idle_hours():
    m = Monitor(Settings(warmup=5, cooldown=2))
    assert m.update(300, True) == []
    assert m.meter.started == 0
    m.update(3600, False)
    m.update(3639, True)
    m.update(7200, False)
    m.update(7800, True)
    assert m.meter.started == 0
    assert m.update(14400 + 639, True) == ["cooling"]
    assert m.update(14401 + 639, True) == []
    assert m.update(16200 + 639, True) == ["cooling_repeat"]
    assert m.meter.hours == 4.5
    m.update(16839, False)
    m.update(17440, False)
    assert m.meter.run == 0
    assert m.meter.seconds == 16200 + 120
    m.update(18000, True)
    assert m.meter.run == 300
    assert m.meter.started == 17700
    assert m.update(32100, True) == ["cooling"]


def test_unknown_data_and_reloads_do_not_count_offline_time_or_repeat():
    m = Monitor(Settings())
    m.update(0, True)
    assert m.update(14400, True) == ["cooling"]
    m.update(14400, None)
    m.update(14800, True)
    assert m.meter.hours == 4
    restored = Monitor(Settings(), m.snapshot())
    assert restored.update(20000, True) == []
    assert restored.meter.hours == 4
    assert restored.update(21800, True) == ["cooling_repeat"]
    assert restored.update(25000, True) == []


def test_discharge_and_grid_are_distinct_continuous_episodes():
    m = Monitor(Settings())
    assert m.update(0, True, False, 490) == []
    assert m.update(300, True, False, 485) == []
    assert m.update(301, True, False, 490) == ["discharge"]
    assert m.update(700, True, False, 512) == []
    assert m.update(800, True, True, 0) == []
    assert m.update(1399, True, True, 0) == []
    assert m.update(1400, True, True, 0) == ["mains"]
    assert m.update(1500, True, True, 500) == []
    m.update(1600, False, True)
    m.update(1650, True, True)
    assert m.update(2250, True, True) == ["mains"]


@pytest.mark.parametrize("state", [
    (False, False, 400), (None, False, 400), (True, True, 400),
    (True, None, 400), (True, False, 0), (True, False, None),
])
def test_interruption_cancels_pending_discharge(state):
    m = Monitor(Settings())
    m.update(0, True, False, 500)
    m.update(299, *state)
    assert m.update(302, True, False, 500) == []
    assert m.update(602, True, False, 500) == []
    assert m.update(603, True, False, 500) == ["discharge"]


def test_oil_and_plugs_are_independent():
    m = Monitor(Settings(oil_interval=10, plug_interval=20, first=0, second=0))
    m.update(0, True)
    assert m.update(36000, True) == ["oil"]
    assert m.update(36000, True) == []
    m.service("oil", 36000)
    m.update(36000, True)
    assert m.remaining("oil") == 10
    assert m.update(72000, True) == ["oil", "plug"]
    m.service("plug", 72000)
    assert m.meter.oil_date == 36000
    assert m.meter.plug_hours == 20
    assert m.remaining("plug") == 20


def test_frequency_window_and_missing_signal():
    m = Monitor(Settings(max_span=2))
    m.update(0, True, frequency=49.5)
    assert m.update(10, True, frequency=53.5) == []
    assert m.span == 4
    assert m.update(130, True, frequency=53.5) == ["unstable"]
    assert m.update(181, True, frequency=53.5) == []
    assert m.span == 0
    assert m.unstable is False
    m.update(190, None)
    assert m.span is None
    assert m.unstable is None


def test_message_is_localized_and_does_not_invent_missing_soc():
    data = dict(name="Test", kind="cooling", minutes=270, soc=None, frequency=50)
    alert = message("uk", data)
    assert "4:30" in alert and "охолодження" in alert
    assert "%" not in alert and "Hz" not in alert
    assert "Battery: 0%" in message("en", {**data, "soc": 0})

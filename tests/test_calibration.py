"""Gas meter observations: coverage, model selection and prospective estimates."""

import json

import pytest

from custom_components.generator_monitor.calibration import fit, sample, usable
from custom_components.generator_monitor.engine import Monitor, Settings


def monitor(**options):
    return Monitor(Settings(fuel="natural_gas", calibrate_gas=True, gap=0, **options))


def run(m, start, watts, seconds=3600):
    m.update(start, True, power=watts)
    m.update(start + seconds, False)
    m.update(start + seconds + 1, False)
    return m.meter.history[0]


def test_curve_replaces_flat_rate_and_only_affects_future_intervals():
    m = monitor(fuel_price=8)
    for i in range(1, 6):
        t = 4000*i
        record = run(m, t, 1000*i)
        assert usable(record)
        m.calibrate(t, 0.5 + 0.2*i + 0.15, 0.15, False)
        assert m.gas_model.count == i
        if i < 3:
            assert m.gas_model.slope == 0 and m.gas_error is None
    assert m.gas_model.base == pytest.approx(0.5)
    assert m.gas_model.slope == pytest.approx(0.2)
    assert m.gas_error == pytest.approx(0.08)
    assert m.fuel_rate(0) == pytest.approx(0.7)
    assert m.fuel_rate(8000) == pytest.approx(1.5)
    assert m.fuel_rate(None) is None
    m = Monitor(m.settings, json.loads(json.dumps(m.snapshot())))
    previous = m.meter.fuel_totals["natural_gas"]["quantity"]
    m.update(25000, True, power=1500)
    m.update(26800, True, power=3500)
    m.update(28600, False)
    assert m.meter.run_fuels["natural_gas"] == pytest.approx({"quantity": 1, "cost": 8})
    assert m.meter.fuel_totals["natural_gas"]["quantity"] == pytest.approx(previous + 1)


def test_correction_exclusion_and_similar_loads():
    m = monitor(fuel_rate=1.4)
    assert m.fuel_rate(3000) == 1.4
    for i, power in enumerate((2900, 3000, 3100)):
        run(m, i*4000, power, 1800 if i == 0 else 3600)
        m.calibrate(i*4000, 1.1, 0.1, False)
    assert m.gas_model.slope == 0
    assert m.gas_model.base == pytest.approx(3 / 2.5)
    m.calibrate(0, 3.0, 0, True)
    assert len(m.meter.gas_samples) == 3
    assert m.gas_model.count == 2
    assert m.gas_model.base == pytest.approx(1)
    m.calibrate(0, 0.6, 0.1, False)
    assert m.gas_model.count == 3
    assert m.gas_model.base == pytest.approx(1)
    for t in (0, 4000, 8000):
        m.calibrate(t, 1, 0, True)
    assert m.gas_model is None and m.fuel_rate(2000) == 1.4


def test_estimated_idle_and_missing_power_or_runtime():
    m = monitor(warmup=5, cooldown=5)
    good = run(m, 1000, 3000, 3000)
    assert good["seconds"] == 3600 and usable(good)
    m.calibrate(good["start"], 1.2, 0, False)
    assert m.gas_model.low_kw == 2.5
    m.update(5000, True, power=3000)
    m.update(5600, True)
    m.update(6800, False)
    m.update(6801, False)
    assert not usable(m.meter.history[0])
    m.calibrate(4700, 10, 0, False)
    assert m.meter.gas_samples[0]["excluded"]
    assert m.gas_model.count == 1
    assert not usable(run(m, 8000, 2000, 300))
    assert not usable(run(m, 9000, None))
    m.update(14000, True, power=2000)
    m.update(15000, None)
    m.update(15100, True, power=2000)
    m.update(16000, False)
    m.update(16001, False)
    assert not usable(m.meter.history[0])


@pytest.mark.parametrize("volume,other", [
    (0, 0), (-1, 0), (1, 1), (1, 2), (1, -1), (float("inf"), 0), (1, float("nan")),
])
def test_invalid_meter_values_do_not_overwrite_good_data(volume, other):
    m = monitor()
    run(m, 0, 2000)
    m.calibrate(0, 1, 0, False)
    with pytest.raises(ValueError):
        m.calibrate(0, volume, other, False)
    assert m.gas_model.base == 1


def test_legacy_records_unknown_cycle_and_mixed_fuels():
    m = monitor()
    legacy = dict(start=10, end=3610, seconds=3600, measured_seconds=3600,
                  kwh=2, fuels={"natural_gas": {"quantity": 1}})
    m.meter.history.append(legacy)
    m.calibrate(10, 1, 0, False)
    assert m.gas_model.count == 1
    with pytest.raises(ValueError):
        m.calibrate(11, 1, 0, False)
    legacy["fuels"]["petrol"] = {"quantity": 1}
    with pytest.raises(ValueError):
        sample(legacy, 1, 0, False)
    with pytest.raises(ValueError):
        Monitor(Settings(), m.snapshot()).calibrate(10, 1, 0, False)


def test_unphysical_fit_falls_back_to_weighted_mean():
    for rates in ((3, 2, 1), (0.1, 0.2, 2)):
        rows = [dict(seconds=3600, kwh=i+1, volume=rate, other=0, excluded=False)
                for i, rate in enumerate(rates)]
        model = fit(rows)
        assert model.slope == 0 and model.base == pytest.approx(sum(rates) / 3)


def test_excluded_readings_cannot_displace_valid_ones():
    m = monitor()
    for i in range(62):
        run(m, i * 4000, 2000)
        m.calibrate(i * 4000, 1.25 if i < 31 else 7, 0, i >= 31)
    assert len(m.meter.gas_samples) == 60
    assert m.gas_model.count == 30
    assert m.fuel_rate(2000) == pytest.approx(1.25)

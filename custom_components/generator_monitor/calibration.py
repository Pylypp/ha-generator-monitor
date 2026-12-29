"""Fit gas volume = base rate × running hours + load coefficient × kWh."""

from dataclasses import dataclass
from math import isfinite

MIN_RUN_SECONDS = 600
MIN_SPAN_KW = 0.5
MAX_SAMPLES = 30


def gas_run(run):
    """Only accept single-fuel cycles. Older logs have no explicit fuel tag."""
    return run.get("gas_cycle", set(run["fuels"]) == {"natural_gas"})


def usable(run):
    """Reject short observations, missing power and extended gaps in engine time."""
    observed = run["seconds"] - run.get("idle_seconds", 0)
    gap = run.get("gap_seconds", run["end"] - run["start"] - run["seconds"])
    return (
        gas_run(run)
        and observed >= MIN_RUN_SECONDS
        and run["kwh"] is not None
        and run["measured_seconds"] >= 0.99 * observed
        and gap <= 0.01 * observed
    )


def sample(run, volume, other, exclude):
    if not gas_run(run) or run["seconds"] <= 0:
        raise ValueError("Select a completed natural gas run")
    if not (isfinite(volume) and isfinite(other) and 0 <= other < volume <= 1_000_000):
        raise ValueError("Gas use must be positive and exceed other consumption")
    return {
        "start": run["start"], "seconds": run["seconds"], "kwh": run["kwh"],
        "volume": volume, "other": other, "excluded": exclude or not usable(run),
    }


@dataclass(frozen=True)
class GasModel:
    count: int
    low_kw: float
    high_kw: float
    base: float
    slope: float

    def rate(self, kw: float) -> float:
        # A fitted intercept is not evidence of the true no-load consumption.
        return self.base + self.slope * min(self.high_kw, max(self.low_kw, kw))


def fit(samples):
    """Duration-weighted linear fit to cycle averages, without synthetic points."""
    points = []
    for row in samples:
        if row["excluded"]:
            continue
        hours = row["seconds"] / 3600
        points.append((hours, row["kwh"] / hours, (row["volume"] - row["other"]) / hours))
    if not points:
        return None
    hours = sum(h for h, _, _ in points)
    mean_kw = sum(h * kw for h, kw, _ in points) / hours
    mean_rate = sum(h * rate for h, _, rate in points) / hours
    low = min(kw for _, kw, _ in points)
    high = max(kw for _, kw, _ in points)
    slope = 0
    if len(points) >= 3 and high - low >= MIN_SPAN_KW:
        variance = sum(h * (kw - mean_kw) ** 2 for h, kw, _ in points)
        covariance = sum(h * (kw - mean_kw) * (rate - mean_rate) for h, kw, rate in points)
        candidate = covariance / variance
        # Do not learn a falling rate or negative idle consumption from noisy runs.
        if 0 < candidate <= mean_rate / mean_kw:
            slope = candidate
    return GasModel(len(points), low, high, mean_rate - slope * mean_kw, slope)


def validation_error(samples):
    """Leave out one cycle at a time; report mean absolute error in m³/h."""
    used = [row for row in samples if not row["excluded"]]
    if len(used) < 5:
        return None
    errors = []
    for i, row in enumerate(used):
        model = fit(used[:i] + used[i+1:])
        hours = row["seconds"] / 3600
        rate = (row["volume"] - row["other"]) / hours
        errors.append(abs(model.rate(row["kwh"] / hours) - rate))
    return sum(errors) / len(errors)

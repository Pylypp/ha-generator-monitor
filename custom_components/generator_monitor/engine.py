"""Generator accounting and reminder rules. Times are UTC seconds, not local clocks."""

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from . import calibration

HISTORY_LIMIT = 30
FUELS = ("off", "petrol", "diesel", "lpg", "natural_gas")


@dataclass(frozen=True)
class Settings:
    # Minutes, except for service intervals (hours) and frequency span (Hz).
    warmup: int = 0
    cooldown: int = 0
    gap: int = 10
    first: int = 240
    second: int = 270
    mains_delay: int = 10
    discharge_delay: int = 5
    oil_interval: int = 100
    plug_interval: int = 300
    max_span: float = 0
    rated_watts: int = 0
    overload_percent: int = 100
    overload_seconds: int = 30
    fuel: str = "off"
    fuel_rate: float = 0
    fuel_price: float = 0
    calibrate_gas: bool = False


@dataclass
class Meter:
    seconds: float = 0
    run: float = 0
    in_cycle: bool = False
    started: float | None = None
    stopped: float | None = None
    cooling_stage: int = 0
    oil_hours: float = 0
    plug_hours: float = 0
    oil_date: float | None = None
    plug_date: float | None = None
    sent: list[str] = field(default_factory=list)
    energy: float = 0
    run_energy: float = 0
    measured_seconds: float = 0
    peak: float | None = None
    fuel_totals: dict = field(default_factory=dict)
    run_fuels: dict = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)
    services: list[dict] = field(default_factory=list)
    starts: int = 0
    periods: dict = field(default_factory=dict)
    gas_samples: list[dict] = field(default_factory=list)
    gas_cycle: bool | None = None
    warmup_seconds: float = 0

    @property
    def hours(self) -> float:
        return self.seconds / 3600


class Monitor:
    """Track observed engine time independently from the inverter's AC selection."""

    def __init__(self, settings: Settings, saved: dict | None = None, tz=timezone.utc):
        self.settings = settings
        self.meter = Meter(**(saved or {}))
        self._fit_gas()
        self.tz = tz
        self.running: bool | None = None
        self.power: float | None = None
        self.load: float | None = None
        self.overloaded: bool | None = None
        self._previous: float | None = None
        self._since: dict[str, float] = {}
        self._samples: deque[tuple[float, float]] = deque()
        self.span: float | None = None
        self.unstable: bool | None = None

    def snapshot(self) -> dict:
        return asdict(self.meter)

    def _fit_gas(self):
        self.gas_model = calibration.fit(self.meter.gas_samples)
        self.gas_error = calibration.validation_error(self.meter.gas_samples)

    def calibrate(self, start, volume, other, exclude):
        """A correction replaces an observation, never a second vote for the same run."""
        if self.settings.fuel != "natural_gas" or not self.settings.calibrate_gas:
            raise ValueError("Enable natural gas calibration first")
        run = next((r for r in self.meter.history if r["start"] == start), None)
        if run is None:
            raise ValueError("The selected run is not in this generator's log")
        row = calibration.sample(run, volume, other, exclude)
        # Logging an uncertain reading must not evict a valid calibration point.
        samples = [r for r in self.meter.gas_samples if r["start"] != start]
        same_group = [r for r in samples if r["excluded"] == row["excluded"]]
        limit = HISTORY_LIMIT if row["excluded"] else calibration.MAX_SAMPLES
        if len(same_group) >= limit:
            samples.remove(same_group[-1])
        self.meter.gas_samples = [row, *samples]
        self._fit_gas()

    def fuel_rate(self, watts):
        s = self.settings
        if s.fuel == "natural_gas" and s.calibrate_gas and self.gas_model and watts is not None:
            return self.gas_model.rate(watts / 1000)
        return s.fuel_rate or None

    def remaining(self, part: str) -> float:
        return (
            getattr(self.meter, f"{part}_hours")
            + getattr(self.settings, f"{part}_interval")
            - self.meter.hours
        )

    def service(self, part: str, now: float) -> None:
        setattr(self.meter, f"{part}_hours", self.meter.hours)
        setattr(self.meter, f"{part}_date", now)
        self.meter.services.insert(0, {
            "part": part, "time": now, "hours": round(self.meter.hours, 2),
        })
        del self.meter.services[HISTORY_LIMIT:]

    @property
    def average(self):
        m = self.meter
        if not m.measured_seconds:
            return None
        return round(m.run_energy * 3_600_000 / m.measured_seconds, 1)

    def calendar(self, now: float) -> None:
        """Only the current local day, month and year need counters."""
        day = datetime.fromtimestamp(now, self.tz).date().isoformat()
        for key, period in (("day", day), ("month", day[:7]), ("year", day[:4])):
            if self.meter.periods.get(key, {}).get("period") != period:
                self.meter.periods[key] = {"period": period, "count": 0}

    def _fuel(self, seconds, watts):
        s = self.settings
        if not seconds:
            return
        if s.fuel != "natural_gas":
            self.meter.gas_cycle = False
        rate = self.fuel_rate(watts)
        if s.fuel == "off" or rate is None:
            return
        quantity = seconds * rate / 3600
        for ledger in (self.meter.fuel_totals, self.meter.run_fuels):
            row = ledger.setdefault(s.fuel, {"quantity": 0, "cost": 0})
            row["quantity"] += quantity
            row["cost"] += quantity * s.fuel_price

    def _finish(self):
        m = self.meter
        cooldown = self.settings.cooldown * 60
        m.seconds += cooldown
        self._fuel(cooldown, 0)
        record = {
            "start": m.started, "end": m.stopped, "seconds": round(m.run + cooldown),
            "measured_seconds": round(m.measured_seconds),
            "kwh": round(m.run_energy, 5) if m.measured_seconds else None,
            "average_w": self.average, "peak_w": m.peak,
            "fuels": {
                fuel: {key: round(value, 4) for key, value in row.items()}
                for fuel, row in m.run_fuels.items()
            },
        }
        if m.gas_cycle or "natural_gas" in m.run_fuels:
            record.update(
                gas_cycle=m.gas_cycle if m.gas_cycle is not None else set(m.run_fuels) == {"natural_gas"},
                idle_seconds=m.warmup_seconds + cooldown,
                gap_seconds=round(max(0, m.stopped - m.started - m.run)),
            )
        m.history.insert(0, record)
        del m.history[HISTORY_LIMIT:]
        m.run = m.run_energy = m.measured_seconds = 0
        m.peak = None
        m.run_fuels = {}
        m.gas_cycle = None
        m.warmup_seconds = 0
        m.in_cycle = False
        m.stopped = None
        m.cooling_stage = 0

    def _advance(self, now: float, running: bool | None) -> None:
        m, s = self.meter, self.settings
        if self.running and self._previous is not None:
            seconds = max(0, now - self._previous)
            m.seconds += seconds
            m.run += seconds
            self._fuel(seconds, self.power)
            # The last valid reading describes the interval ending now, not the next one.
            if self.power is not None:
                kwh = self.power * seconds / 3_600_000
                m.energy += kwh
                m.run_energy += kwh
                m.measured_seconds += seconds
        self._previous = now
        self.running = running

        # Short interruptions keep the cycle and its alerts, not extra engine hours.
        # Missing telemetry is neither a new start nor proof of a shutdown.
        if m.stopped is not None and now - m.stopped > s.gap * 60:
            self._finish()
        self.calendar(now)
        if running:
            if not m.in_cycle:
                m.in_cycle = True
                m.started = now - s.warmup * 60
                m.run = s.warmup * 60
                m.seconds += m.run
                m.gas_cycle = s.fuel == "natural_gas"
                m.warmup_seconds = m.run
                self._fuel(m.run, 0)
                m.starts += 1
                for counter in m.periods.values():
                    counter["count"] += 1
            m.stopped = None
        elif running is False and m.stopped is None and m.in_cycle:
            m.stopped = now

    def _episode(self, key: str, active: bool | None, now: float, delay: float) -> bool:
        """Fire once per continuous episode. Unknown telemetry cannot rearm an alert."""
        sent = self.meter.sent
        if not active:
            self._since.pop(key, None)
            if active is False and key in sent:
                sent.remove(key)
            return False
        since = self._since.setdefault(key, now)
        if now - since < delay or key in sent:
            return False
        sent.append(key)
        return True

    def update(
        self,
        now: float,
        running: bool | None,
        grid: bool | None = None,
        discharge: float | None = None,
        frequency: float | None = None,
        power: float | None = None,
    ) -> list[str]:
        self._advance(now, running)
        m, s = self.meter, self.settings
        alerts = []
        self.power = max(0, power) if running and power is not None else None
        if self.power is not None:
            m.peak = max(m.peak or 0, self.power)
        self.load = (
            self.power * 100 / s.rated_watts
            if self.power is not None and s.rated_watts else None
        )
        self.overloaded = (
            self.load > s.overload_percent
            if self.load is not None else (False if running is False else None)
        )
        if running:
            # If a reload skips a threshold, send only the most recent reminder.
            if s.second and m.cooling_stage < 2 and m.run >= s.second * 60:
                alerts.append("cooling_repeat")
                m.cooling_stage = 2
            elif s.first and m.cooling_stage == 0 and m.run >= s.first * 60:
                alerts.append("cooling")
                m.cooling_stage = 1

        if running and frequency is not None and frequency > 0:
            self._samples.append((now, frequency))
            while self._samples[0][0] < now - 180:
                self._samples.popleft()
            values = [value for _, value in self._samples]
            self.span = max(values) - min(values)
            self.unstable = bool(s.max_span and self.span > s.max_span)
        else:
            self._samples.clear()
            self.span = None
            self.unstable = False if running is False else None

        mains = running and grid
        drain = running and (None if grid is None else not grid)
        if drain:
            drain = None if discharge is None else discharge > 0
        for key, active, delay in (
            ("mains", mains, s.mains_delay * 60),
            ("discharge", drain, s.discharge_delay * 60 + 1),
            ("overload", self.overloaded, s.overload_seconds),
            ("unstable", self.unstable, 120),
            ("oil", self.remaining("oil") <= 0, 0),
            ("plug", self.remaining("plug") <= 0, 0),
        ):
            if self._episode(key, active, now, delay):
                alerts.append(key)
        return alerts

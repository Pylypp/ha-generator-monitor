# Generator Monitor for Home Assistant

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5)](https://github.com/hacs/default/pull/17568)
[![Latest release](https://img.shields.io/github/v/release/Pylypp/ha-generator-monitor)](https://github.com/Pylypp/ha-generator-monitor/releases/latest)
[![Home Assistant 2026.2.3 or newer](https://img.shields.io/badge/Home%20Assistant-2026.2.3%2B-18BCF2)](#install)
[![HACS and Hassfest validation](https://img.shields.io/github/actions/workflow/status/Pylypp/ha-generator-monitor/validate.yml?branch=main&label=HACS%20%26%20Hassfest)](https://github.com/Pylypp/ha-generator-monitor/actions/workflows/validate.yml)
[![MIT license](https://img.shields.io/github/license/Pylypp/ha-generator-monitor)](LICENSE)

Track engine hours, cooling breaks and maintenance using sensors already in Home
Assistant. Get an alert if the engine is running but the battery keeps draining,
or if the grid returns and the generator is still running. No generator-specific
API, cloud account or YAML is required.

Generator Monitor is a community integration in the **default HACS catalog**.
You don't need to add a custom repository.

[![Open Generator Monitor in Marketplace (HACS)](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Pylypp&repository=ha-generator-monitor&category=integration)

![Overview of output, engine hours, energy, fuel and maintenance](examples/overview.png)

The screenshots show the bundled card with **synthetic data**, not a live
generator. [View the run log](examples/history.png) · [Mobile service view](examples/service.png)

**Monitoring only.** This integration cannot start, stop, protect or transfer
loads to a generator. Timing defaults are examples, not operating limits. Use
your equipment manuals and independent safety devices. A missed reading or
notification can delay or prevent a reminder.

**Українська:** облік мотогодин, нагадування про охолодження й обслуговування,
сповіщення про повернення мережі та розряд АКБ. Для початку виберіть сигнал
роботи двигуна. Решта датчиків необов’язкові.

**Русский:** учёт моточасов, напоминания об охлаждении и обслуживании,
оповещения о возврате сети и разряде АКБ. Для начала выберите сигнал работы
двигателя. Остальные датчики необязательны.

## Install

Requires Home Assistant **2026.2.3** or newer.

1. Search for **Generator Monitor** in **Marketplace** (**HACS** on older versions).
2. Download the integration and restart Home Assistant.
3. [Add Generator Monitor](https://my.home-assistant.io/redirect/config_flow_start/?domain=generator_monitor)
   or go to **Settings → Devices & services → Add integration** and select
   **Generator Monitor**.

For a manual install, copy `custom_components/generator_monitor` into your
Home Assistant configuration's `custom_components` directory, restart and
follow step 3.

### Add the dashboard

Reload the HA frontend after the restart. Choose **Edit dashboard → Add card →
Generator Monitor**, or add a Manual card with this configuration:

```yaml
type: custom:generator-monitor-card
```

The integration registers the card, not a new dashboard. It never changes an
existing view. For a dedicated dashboard, create an **empty** dashboard and
paste [the complete configuration](examples/dashboard.yaml) into its raw
configuration editor. Do not replace a dashboard containing other cards.

By default the card follows the first visible Generator Monitor **Engine hours**
sensor. If you have multiple generators, add an `entity` property with the
entity ID of the desired **Engine hours** sensor. `title` overrides the heading.
Keep that sensor enabled. The card groups the remaining entities by generator,
not by their display names.

- **Overview:** output, load, cycle duration, energy, estimated fuel and
  service indicators. Open a reading for its native HA details.
- **Graphs:** 24 hours of power, frequency and cycle duration, using HA's
  built-in history graph. Requires History and recorded source metrics.
- **Run log:** the last 30 completed cycles, newest first. Bar lengths compare
  runtime. A short signal interruption does not create another record.
- **Service:** hours remaining and the last 30 oil or spark plug service button
  presses. Correcting a reading is not a service event.

The card can record gas measurements when calibration is enabled. It cannot
control hardware. A reload of the integration preserves the logs. On an
upgrade from 0.1.0 existing engine hours and service settings remain unchanged.
New counters and logs start when the new version observes activity; no past
energy, starts or fuel consumption are inferred from the hour meter.

## Choose the inputs

Name the generator and select an **engine running signal**. Verify that it
stays active when the engine runs without a load, including when utility power
returns. A binary sensor, switch or input boolean is active when `on`. A numeric
sensor is active above the threshold (default `0`). For example, use a dedicated
generator frequency sensor that reports `0` when stopped. An unavailable
reading does **not** mean stopped. Do not use output watts as a running signal.

Add one entry per generator. Each needs a different signal. Use **Reconfigure**
to change inputs or recipients without deleting the meter. All other inputs are
optional:

- **Grid connected:** `on` means the utility supply is present, not necessarily
  selected by the inverter.
- **Battery discharge:** positive when discharging, zero or negative otherwise.
  Requires the grid signal. Normalize reversed signs before selecting a sensor.
- **Battery charge:** state of charge in percent, included in run reminders.
- **Generator frequency:** Hz, used for a rolling three-minute spread (maximum
  minus minimum). This can be the same sensor as the running signal.
- **Power:** dedicated generator power, or shared AC import with a source
  selector. The result is in W. A kW reading is converted; unitless input is
  assumed to be W. Energy readings such as kWh are not power.
- **Notification recipients:** existing `notify` entities, including Telegram.
  No bot token or chat ID goes into this integration. Leave empty for events
  only.

### Shared AC input example

For a LuxPower Bcaa installation that reports both supplies through **Power
from Grid**, select that sensor for power and **AC Input Type** for the shared
source. Check the raw states in **Developer Tools → States**: `Generator`
passes through import power, `Grid` gives zero and other values give `unknown`.
This measures power at the inverter input, not loads connected elsewhere.
Do not sum this result with the shared input. Leave the selector empty for a
dedicated generator power sensor.

## Load, energy and fuel

Select the power sensor under **Reconfigure**. Under **Configure**, enter the
continuous rating in watts for the actual fuel and operating conditions, not
the advertised peak. Zero disables percentage and overload monitoring.

**Example:** for a 4,000 W continuous rating, a threshold of 90% and a delay of
30 seconds, an alert requires more than 3,600 W continuously for 30 seconds.
The load flag changes immediately. No shutdown or transfer is performed.

Energy is integrated from the preceding nonnegative W reading over observed
running seconds. A 2,000 W reading held for 30 minutes adds 1 kWh. A missing
reading suspends integration until the next valid sample. The cycle average
is time-weighted over metered seconds; the peak is the highest observed sample.
The run log shows metered time separately from engine time. Use **Generated
energy** for the cumulative kWh sensor, not the resetting cycle reading.
Check that the power source actually reports unavailable when it loses data:
a frozen numeric state cannot be distinguished from a constant load.

Fuel estimation is optional and **not a flow meter**. Choose petrol, diesel
or LPG in litres, or natural gas in cubic metres. By default, enter an hourly
rate measured at your representative load. Fixed-rate estimates use engine
hours, including configured warm-up and cool-down. Price is per litre or m³ in
Home Assistant's configured currency. Zero disables cost estimates.

**Example:** natural gas at 1.2 m³/h for 2 h 15 min produces an estimate of
2.7 m³. At 8 currency units/m³ this costs 21.60. These numbers are illustrative,
not a consumption specification. Each fuel keeps separate totals. Changing a
rate or price affects future increments only. Manual hour corrections do not
rewrite energy or fuel history.

Starts count new cycles, not signal transitions. Today, month and year follow
the Home Assistant time zone. The **Starts and run log** sensor exposes the
`runs` attribute with start and stop timestamps (Unix seconds), accounted
seconds, metered seconds, kWh, average and peak watts, and per-fuel estimates.
The stop timestamp is the observed stop, not the end of the grace period.

### Calibrate natural gas from a household meter

1. Select a **power** sensor under **Reconfigure**. Under **Configure**, select
   **Natural gas** and enable **Calibrate natural gas from the run log**. The
   hourly rate is now optional. Zero means no estimate until the first usable
   measurement. Without power data, only a nonzero fallback rate is used.
2. Note the meter reading including decimals just before starting the engine
   and immediately after stopping it. Capture the whole cycle, including
   warm-up and cool-down. Do not wait for the log to update to read the meter.
3. Once the signal gap has expired (default 10 minutes), open **Run log**,
   find the completed cycle by start and stop time and choose **Enter gas
   readings**. Decimal commas and points both work.
4. Enter the **total m³** used by the stove, boiler and other appliances
   during that interval, not an hourly rate. If you do not know their usage,
   check **Exclude**. The measurement stays in the log but does not train
   the model. To correct it, re-enter both readings for the same cycle.

![Calibration form with synthetic readings](examples/calibration.png)

For example, `1203.615 − 1200.215 − 0.100 = 3.300 m³` for the generator.
The card subtracts the meter readings locally. It sends only the difference,
other consumption, exclusion flag and cycle reference to Home Assistant.
These values are visible in HA to users with access to the relevant sensors.
The sensor stores up to 30 accepted and 30 excluded samples per generator.
The last 30 logged runs can be edited. Re-entering a sample replaces it.

- The run log shows net m³, m³/h and, when energy is positive, m³/kWh.
  Mixed-fuel runs are ineligible. Short runs (under 10 observed minutes),
  runs missing more than 1% of power coverage or with more than 1% unaccounted
  time are logged but excluded. Configured idle allowances count toward engine
  time, not required power coverage.
- Initially the model uses total net m³ divided by total hours. At least
  three usable runs spanning **0.5 kW** or more in average power are required
  for a duration-weighted straight-line fit of m³/h against kWh divided by
  engine hours. A falling slope or negative intercept falls back to the mean.
  A single operating point cannot establish idle consumption.
- The model applies to **future intervals only**. Power outside the observed
  range uses the nearest boundary rate, including estimated idle time. The
  result is approximate, especially for varying loads. Existing estimates,
  meter hours and costs are not rewritten or added to the measurements.
- The card displays the observed load range. From five usable samples it
  shows the mean absolute error (m³/h) when predicting each run from the
  others. This is not a guarantee of accuracy on future runs.

For automations, `generator_monitor.calibrate_gas` targets the **Starts and
run log** sensor. Use the exact `start` from its `runs` attribute, `volume`
(gross meter difference in m³), optional `other` (m³) and `exclude` (boolean).
The offline demo `examples/preview.html?tab=history&gas` shows the form without
saving or connecting to HA.

## Timing and alerts

Use **Configure** to set timing and service intervals. Input changes are
processed immediately. An active cycle also updates every ten seconds.

- `cooling` and `cooling_repeat`: once at **4:00** and **4:30** of runtime by
  default. The second time is measured from the start, not from the first
  reminder. Set both to zero to disable.
- `mains`: grid present and engine running together for **10 minutes**.
- `discharge`: grid absent, engine running and battery discharging continuously
  for **more than 5 minutes**. Check the inverter input and load; this condition
  alone cannot diagnose the cause.
- `unstable`: the three-minute frequency spread stays above the chosen limit
  for two minutes. The limit defaults to zero (disabled).
- `overload`: load stays strictly above the configured percentage for the
  configured delay (defaults: 100%, 30 seconds). Requires rated power.
- `oil` and `plug`: service due, initially every **100** and **300** engine
  hours respectively. Set the intervals for your engine before relying on them.

Each alert fires a `generator_monitor_alert` event with `entry_id`, `name`,
`kind`, `minutes`, `hours`, `soc`, `frequency`, `watts`, `load_percent` and
`rated_watts`. Missing measurements are null.
Use an event trigger and filter by `kind` for other notification services.
Selected recipients also receive plain text via `notify.send_message` in the
Home Assistant system language (English, Ukrainian or Russian; English fallback).
Delivery is not retried.

### Meter and maintenance

An explicit off signal stops the clock immediately. A restart within the gap
(default **10 minutes**, inclusive) resumes that cycle without adding idle time
or repeating cooling alerts. A longer stop ends the cycle. Optional estimates
for unobserved warm-up and cool-down default to zero. Warm-up is added once
at start; cool-down is added to the total only after the gap expires.

Unknown readings pause accounting. The total, cycle, service records and sent
reminders are stored locally. Unobserved downtime is not added after a restart.
Pending continuous-condition timers and the frequency window start over.
Deleting an integration entry deletes its meter.

To import an existing meter, leave recipients empty at first. Set **Correct
engine hours**, then enter the **meter readings** at the last oil and spark
plug changes (not hours remaining). Adjust the intervals and check the due
flags before selecting recipients. Entering a historical reading clears its
unknown service date. After actual service, use the corresponding **Record**
button to save the current reading and time.

## Development

Use Python 3.13 in a clean virtual environment. Tests run against a local
Home Assistant test instance with simulated time and mocked notifications.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Edit `tools/labels.json` for UI translations, then run
`python tools/build_assets.py` to regenerate translations and brand icons.
Open `examples/preview.html` locally to try the card with synthetic readings.
Set `?lang=uk` or `?lang=ru` to change its language. History graphs and native
entity dialogs need the HA frontend. With Chromium available, run
`python tools/render_preview.py` for responsive layout checks and screenshots.
Set `CHROMIUM` to override the default `chromium --headless` command.

When [reporting an issue](https://github.com/Pylypp/ha-generator-monitor/issues),
include versions, input types and a short timeline. Remove credentials, serial
numbers and personal identifiers.

[MIT license](LICENSE)

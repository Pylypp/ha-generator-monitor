# Generator Monitor for Home Assistant

Track engine hours, cooling breaks and maintenance using sensors already in Home
Assistant. Get an alert if the engine is running but the battery keeps draining,
or if the grid returns and the generator is still running. No generator-specific
API, cloud account or YAML is required.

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

Requires Home Assistant **2026.2.3** or newer. This is a HACS **custom
repository**, not a default catalog entry.

1. [Open the repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Pylypp&repository=ha-generator-monitor&category=integration)
   or open **HACS → ⋮ → Custom repositories**. Enter
   `https://github.com/Pylypp/ha-generator-monitor`, select **Integration** and
   choose **Add**.
2. Find **Generator Monitor** in HACS, download it and restart Home Assistant.
3. [Add Generator Monitor](https://my.home-assistant.io/redirect/config_flow_start/?domain=generator_monitor)
   or open **Settings → Devices & services → Add integration**.

For a manual install, copy `custom_components/generator_monitor` into your
Home Assistant configuration's `custom_components` directory, restart and
follow step 3.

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
- `oil` and `plug`: service due, initially every **100** and **300** engine
  hours respectively. Set the intervals for your engine before relying on them.

Each alert fires a `generator_monitor_alert` event with `entry_id`, `name`,
`kind`, `minutes`, `hours`, `soc` and `frequency`. The last two can be null.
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
When [reporting an issue](https://github.com/Pylypp/ha-generator-monitor/issues),
include versions, input types and a short timeline. Remove credentials, serial
numbers and personal identifiers.

[MIT license](LICENSE)

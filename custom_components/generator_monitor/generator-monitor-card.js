// Standalone Lovelace card. All data comes from states visible to this HA user.
const tag = "generator-monitor-card";
const words = {
  on: ["Running", "Працює", "Работает"],
  off: ["Stopped", "Зупинено", "Остановлен"],
  unknown: ["No signal", "Немає сигналу", "Нет сигнала"],
  high: ["High load", "Високе навантаження", "Высокая нагрузка"],
  missing: ["No generator found", "Генератор не знайдено", "Генератор не найден"],
  overview: ["Overview", "Огляд", "Обзор"],
  graphs: ["Graphs", "Графіки", "Графики"],
  needHA: ["Graphs use Home Assistant history", "Графіки потребують історії Home Assistant", "Для графиков нужна история Home Assistant"],
  history: ["Run log", "Запуски", "Запуски"],
  service: ["Service", "Сервіс", "Сервис"],
  power: ["Output", "Потужність", "Мощность"],
  rated: ["Rated", "Номінал", "Номинал"],
  load: ["Load", "Навантаження", "Нагрузка"],
  run: ["Current cycle", "Поточний цикл", "Текущий цикл"],
  total: ["Engine hours", "Мотогодини", "Моточасы"],
  run_energy: ["This cycle", "За цикл", "За цикл"],
  energy: ["Total energy", "Всього енергії", "Вся выработка"],
  average: ["Average", "Середня", "Средняя"],
  peak: ["Peak", "Пікова", "Пиковая"],
  frequency: ["Frequency", "Частота", "Частота"],
  span: ["Spread · 3 min", "Розкид · 3 хв", "Разброс · 3 мин"],
  fuel: ["Estimated fuel", "Оцінка витрат", "Оценка расхода"],
  fuel_cost: ["Total cost", "Загальна вартість", "Общая стоимость"],
  run_fuel_cost: ["Cycle cost", "Вартість циклу", "Стоимость цикла"],
  fuel_total: ["Total fuel", "Усього пального", "Всего топлива"],
  petrol: ["Petrol", "Бензин", "Бензин"],
  diesel: ["Diesel", "Дизель", "Дизель"],
  lpg: ["LPG", "Скраплений газ", "Сжиженный газ"],
  natural_gas: ["Natural gas", "Природний газ", "Природный газ"],
  oil: ["Oil", "Олива", "Масло"],
  plug: ["Spark plug", "Свічка", "Свеча"],
  left: ["Service remaining", "До обслуговування", "До обслуживания"],
  due: ["Due", "Час заміни", "Пора менять"],
  starts: ["Starts", "Запуски", "Запуски"],
  starts_day: ["Today", "Сьогодні", "Сегодня"],
  starts_month: ["Month", "Місяць", "Месяц"],
  starts_year: ["Year", "Рік", "Год"],
  completed: ["Completed cycles", "Завершені цикли", "Завершённые циклы"],
  empty: ["No records yet", "Ще немає записів", "Пока нет записей"],
  records: ["Recorded service", "Журнал сервісу", "Журнал обслуживания"],
  measured: ["Metered", "Виміряно", "Измерено"],
  gas: ["Gas calibration", "Калібрування газу", "Калибровка газа"],
  gas_rate: ["Estimated m³/hour", "Оцінка за годину", "Оценка за час"],
  gas_samples: ["Samples used", "Враховано вимірів", "Учтено замеров"],
  fixed: ["Average rate", "Середня витрата", "Средний расход"],
  curve: ["Load model", "За навантаженням", "По нагрузке"],
  error: ["Validation MAE", "Середня абсолютна похибка", "Средняя абсолютная ошибка"],
  reading: ["Enter gas readings", "Ввести покази газу", "Ввести показания газа"],
  edit: ["Correct readings", "Уточнити покази", "Исправить показания"],
  before: ["Before start", "До запуску", "До запуска"],
  after: ["After stop", "Після зупинки", "После остановки"],
  other: ["Stove, boiler and other use (m³)", "Плита, котел та інші прилади (м³)", "Плита, котёл и другие приборы (м³)"],
  exclude: ["Exclude if other use is uncertain", "Не враховувати, якщо інші витрати невідомі", "Исключить, если другой расход неизвестен"],
  excluded: ["Excluded", "Не враховано", "Исключён"],
  incomplete: ["Log only: short cycle or missing data", "Лише журнал: короткий цикл або брак даних", "Только журнал: короткий цикл или пропуски данных"],
  net: ["After deduction", "Після віднімання", "После вычета"],
  save: ["Save", "Зберегти", "Сохранить"],
  invalid: ["Check meter readings and deduction", "Перевірте покази та відрахування", "Проверьте показания и вычет"],
  failed: ["Cannot save. Check permissions and cycle.", "Не вдалося зберегти. Перевірте права та цикл.", "Не удалось сохранить. Проверьте права и цикл."],
};

const escapeText = value => String(value).replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const clamp = n => Math.min(100, Math.max(0, Number(n) || 0));
const duration = seconds => {
  const minutes = Math.floor(seconds / 60);
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
};

const style = `
  :host{display:block;container-type:inline-size;--ink:var(--primary-text-color,#182e41);
    --quiet:var(--secondary-text-color,#586b7a);--line:var(--divider-color,#dfe6ec)}
  *{box-sizing:border-box}
  ha-card{display:block;color:var(--ink);background:var(--ha-card-background,var(--card-background-color,#fff));
    overflow:hidden;font:14px/1.4 var(--primary-font-family,system-ui,sans-serif);font-variant-numeric:tabular-nums}
  header{background:#102c40;color:#f2f8fc;padding:20px 22px}
  section{padding:18px 22px}
  .row,nav,.pair{display:flex;align-items:center;justify-content:space-between;gap:10px}
  .pair{flex-wrap:wrap;justify-content:flex-start}
  b,strong{font-weight:650}h2{margin:0;font-size:19px;overflow-wrap:anywhere;line-height:1.25}
  small{display:block;font-size:12px;color:var(--quiet);overflow-wrap:anywhere}
  header small{color:#b4cbd9}
  .badge{color:#c3d6e3;font-size:12px;white-space:nowrap}
  .badge:before{content:"";display:inline-block;background:currentColor;width:8px;height:8px;border-radius:100%;margin-right:6px}
  .on{color:#65e4c2}.warn{color:#ff977b}.danger{color:var(--error-color,#d14432)}
  button{cursor:pointer;border:0;padding:0;background:none;text-align:left;color:inherit;font:inherit}
  button:hover{opacity:.8}button:focus-visible{outline:2px solid #2ca5d3;outline-offset:2px}
  .hero{margin-top:23px;align-items:flex-end;flex-wrap:wrap}
  .hero strong{display:block;font-size:32px;line-height:1.25;letter-spacing:-.6px}
  .hero .tail{text-align:right}.hero .tail strong{font-size:24px}
  .track{background:#8293a633;height:6px;border-radius:6px;margin:8px 0;overflow:hidden}
  .track i{display:block;height:100%;background:#16aa92;border-radius:6px}
  header .track{background:#365065;margin-top:16px}header .track i{background:#ffba43}
  .track .red{background:#f07052}
  nav{justify-content:space-around;border-bottom:1px solid var(--line);gap:0}
  nav button{padding:13px 4px;font-weight:600;flex:1;text-align:center;color:var(--quiet);
    border-bottom:3px solid transparent;font-size:13px}
  nav [aria-pressed=true]{border-color:#f8ad29;color:var(--ink)}
  .grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 12px}
  .grid b{display:block;font-size:18px;overflow-wrap:anywhere}
  .block{margin-top:18px;border-top:1px solid var(--line);padding-top:14px}
  h3{margin:0 0 12px;font-size:14px}
  .record{display:block;width:100%;margin-top:12px}
  .record b{font-size:13px}
  .log{max-height:460px;overflow:auto}
  .log .record{border-top:1px solid var(--line);padding-top:12px}
  .log .record:first-child{border:0;margin-top:0}
  .log .row{flex-wrap:wrap;gap:4px}.log small{margin-top:4px}
  details{margin-top:8px}summary{cursor:pointer;font-weight:600;color:var(--primary-color,#167889)}
  form{padding:12px;margin-top:10px;background:#8293a612;border-radius:10px}
  form label{display:block;font-size:13px;min-width:0;margin-bottom:10px}
  form input[type=text]{box-sizing:border-box;width:100%;padding:9px;border-radius:6px;
    border:1px solid var(--line);background:var(--card-background-color,#fff);color:inherit;font-size:16px}
  form button{background:#116c66;color:white;border-radius:6px;padding:8px 15px}
  form button:disabled{opacity:.5}form output{font-size:13px}form .grid{grid-template-columns:1fr 1fr}
  @container (min-width:580px){.grid{grid-template-columns:repeat(4,minmax(0,1fr))}
    header,section{padding:24px 28px}.hero strong{font-size:42px}.hero .tail strong{font-size:32px}
    nav button{font-size:14px}.service-grid{display:grid;gap:24px;grid-template-columns:1fr 1fr}}
  @container (max-width:355px){header,section{padding:14px}.hero strong{font-size:25px}
    nav button{font-size:12px}.grid b{font-size:16px}.row{gap:6px}}
`;

class GeneratorMonitorCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.tab = "overview";
    this.shadowRoot.addEventListener("input", event => {
      const form = event.target.form;
      if (!form) return;
      const {volume, other} = this.gasValues(form);
      const output = form.querySelector("output");
      const valid = volume > other && volume <= 1000000;
      output.classList.toggle("danger", !valid);
      output.textContent = valid
        ? `${this.t("net")}: ${(volume-other).toLocaleString(this._hass.language, {maximumFractionDigits:6})} m³`
        : Number.isNaN(volume) ? "" : this.t("invalid");
    });
    this.shadowRoot.addEventListener("submit", event => {
      event.preventDefault();
      this.saveGas(event.target);
    });
    this.shadowRoot.addEventListener("click", e => {
      const button = e.target.closest("button");
      if (button?.dataset.tab) {
        this.tab = button.dataset.tab;
        this.render();
        this.shadowRoot.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      } else if (button?.dataset.key) {
        const entityId = this.states[button.dataset.key]?.entity_id;
        if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", {
          bubbles: true, composed: true, detail: {entityId},
        }));
      }
    });
  }
  gasValues(form) {
    const read = key => {
      const raw = form.elements.namedItem(key).value.trim().replace(",", ".");
      return /^\d{1,9}(\.\d{1,6})?$/.test(raw) ? Math.round(Number(raw)*1e6) : NaN;
    };
    return {volume:(read("after") - read("before")) / 1e6, other:read("other") / 1e6};
  }
  async saveGas(form) {
    const {volume, other} = this.gasValues(form);
    const output = form.querySelector("output");
    const button = form.querySelector("button");
    if (!(volume > other && other >= 0 && volume <= 1000000)) {
      output.textContent = this.t("invalid");
      return;
    }
    if (button.disabled) return;
    button.disabled = true;
    try {
      await this._hass.callService("generator_monitor","calibrate_gas",{
        entity_id:this.states.starts.entity_id, start:Number(form.dataset.start),
        volume, other, exclude:form.elements.namedItem("exclude").checked,
      });
      form.closest("details").open = false;
      this.render();
    } catch {
      output.classList.add("danger");
      output.textContent = this.t("failed");
      button.disabled = false;
    }
  }
  setConfig(config) {
    this.config = config;
    this.states = null;
    this.graph = null;
    if (this._hass) this.hass = this._hass;
  }
  getCardSize() { return 12; }
  getGridOptions() { return {columns:12, min_columns:6, rows:"auto"}; }
  static getStubConfig() { return {}; }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!this.config) return;
    const lang = hass.language || "en";
    // A change elsewhere in the home should not redraw the card or reset its scroll.
    if (this.states && old?.language === lang && old.entities === hass.entities &&
        Object.keys(this.states).length && Object.values(this.states).every(
          state => hass.states[state.entity_id] === state)) return;
    const id = state => state?.attributes?.generator_monitor;
    const all = Object.values(hass.states);
    const anchor = this.config.entity ? hass.states[this.config.entity] :
      all.find(s => id(s) && s.attributes.metric === "total");
    this.states = {};
    if (id(anchor)) {
      for (const state of all) {
        if (id(state) === id(anchor)) this.states[state.attributes.metric] = state;
      }
    }
    this.render();
  }

  render() {
    const s = this.states;
    const lang = this._hass.language || "en";
    const index = {uk:1,ru:2}[lang.split("-")[0]] || 0;
    const t = key => words[key]?.[index] || "";
    this.t = t;
    const num = (x, digits=2) => Number(x).toLocaleString(lang,{maximumFractionDigits:digits});
    const value = key => Number.isFinite(Number(s[key]?.state)) ? Number(s[key].state) : null;
    const unit = key => escapeText(s[key]?.attributes.unit_of_measurement || "");
    const show = key => {
      if (value(key) === null) return "—";
      if (key === "run" && unit(key) === "min") return duration(value(key) * 60);
      return `${num(value(key))} ${unit(key)}`;
    };
    const metric = (key, label=key) => s[key] ? `<button data-key="${key}">
      <small>${t(label)}</small><b>${show(key)}</b></button>` : "";
    const track = (pct, warn=false) => `<div class="track"><i class="${warn?"red":""}"
      style="width:${clamp(pct)}%"></i></div>`;
    const meta = s.total?.attributes;
    if (!meta) {
      this.shadowRoot.innerHTML = `<style>${style}</style><ha-card><section>${t("missing")}</section></ha-card>`;
      return;
    }
    const high = s.overload?.state === "on";
    const state = ["on","off"].includes(s.running?.state) ? s.running.state : "unknown";
    const key = s.power ? "power" : "total";
    const head = `<header><div class="row"><h2>${escapeText(this.config.title || meta.name)}</h2>
      <b class="badge ${high?"warn":state}">${t(high?"high":state)}</b></div>
      <div class="row hero"><button data-key="${key}"><small>${t(key)}</small><strong>${show(key)}</strong></button>
      <button class="tail" data-key="run"><small>${t("run")}</small><strong>${show("run")}</strong></button></div>
      ${s.load ? `${track(value("load"),high)}<div class="row"><small>${t("load")} ${show("load")}</small>
        <small>${t("rated")} ${num(meta.rated_watts)} W</small></div>` : ""}</header>`;
    const nav = ["overview","graphs","history","service"].map(tab =>
      `<button data-tab="${tab}" aria-pressed="${this.tab===tab}">${t(tab)}</button>`).join("");
    const service = `<h3>${t("left")}</h3><div class="service-grid">${["oil","plug"].map(part => {
      const k = part + "_left", remaining = value(k), due = s[part+"_due"]?.state === "on";
      return `<button class="record" data-key="${k}"><div class="row"><span>${t(part)}</span>
        <b class="${due?"danger":""}">${due?t("due"):show(k)}</b></div>
        ${track(100 * remaining / meta[part+"_interval"], due)}</button>`;
    }).join("")}</div>`;
    const date = time => new Date(time * 1000).toLocaleString(lang, {
      dateStyle:"short",timeStyle:"short",timeZone:this._hass.config?.time_zone,
    });
    const grid = keys => `<div class="grid">${keys.map(k => metric(k)).join("")}</div>`;
    const gas = s.gas_samples?.attributes;
    const profile = gas ? `<div class="block"><h3>${t("gas")}</h3>${grid(["gas_samples","gas_rate"])}
      ${gas.low_kw == null ? "" : `<small>${t(gas.slope_m3_kwh ? "curve" : "fixed")} ·
        ${num(gas.low_kw,3)}${gas.high_kw === gas.low_kw ? "" : "–"+num(gas.high_kw,3)} kW${gas.mae_m3_h == null ? "" :
          ` · ${t("error")}: ${num(gas.mae_m3_h,3)} m³/h`}</small>`}</div>` : "";
    const gasForm = r => {
      if (!gas?.gas_runs?.includes(r.start)) return "";
      const row = gas.samples.find(x => x.start === r.start);
      const eligible = gas.eligible.includes(r.start);
      const net = row ? row.volume - row.other : 0;
      const input = (name,label,initial="") => `<label>${label}
        <input type="text" inputmode="decimal" autocomplete="off" required
          name="${name}" value="${escapeText(initial)}"></label>`;
      return `${row ? `<small>${row.excluded ? t("excluded") : t("net")}: ${num(net,4)} m³
        ${row.other ? ` (−${num(row.other,4)} m³)` : ""}
        ${row.excluded ? "" : ` · ${num(net*3600/r.seconds,3)} m³/h${r.kwh > 0 ? ` · ${num(net/r.kwh,3)} m³/kWh` : ""}`}</small>` : ""}
        <details name="gas-reading"><summary>${t(row?"edit":"reading")}</summary>
          <form data-start="${Number(r.start)}">
            <div class="grid">${input("before",t("before")+" (m³)")}${input("after",t("after")+" (m³)")}</div>
            ${input("other",t("other"),row?.other ?? 0)}
            <label><input type="checkbox" name="exclude" ${!eligible?"disabled checked":row?.excluded?"checked":""}>
              ${t(eligible?"exclude":"incomplete")}</label>
            <div class="pair"><button type="submit">${t("save")}</button><output class="danger"></output></div>
          </form>
        </details>`;
    };
    let body;
    if (this.tab === "overview") {
      body = grid(["run_energy","energy","average","peak","frequency","span",...(s.power?["total"]:[]),"starts"]);
      if (s.fuel) body += `<div class="block"><h3>${t(meta.fuel)} · ${t("fuel")}</h3>
        <div class="grid">${metric("run_fuel","run_energy")}${metric("run_fuel_cost")}
          ${metric("fuel","fuel_total")}${metric("fuel_cost")}</div></div>`;
      body += profile + `<div class="block">${service}</div>`;
    } else if (this.tab === "graphs") {
      body = `<small>${t("needHA")}</small>`;
    } else if (this.tab === "history") {
      const runs = s.starts?.attributes.runs || [];
      const max = Math.max(1,...runs.map(r => r.seconds));
      body = grid(["starts_day","starts_month","starts_year","starts"]) + profile +
        `<div class="block"><h3>${t("completed")}</h3><div class="log">${runs.map(r =>
          `<div class="record"><div class="row"><b>${date(r.start)} → ${date(r.end)}</b>
            <strong>${duration(r.seconds)}</strong></div>${track(100*r.seconds/max)}
            ${r.kwh == null ? "" : `<small>${num(r.kwh,3)} kWh · ${t("average")} ${num(r.average_w)} W ·
              ${t("peak")} ${num(r.peak_w)} W · ${t("measured")} ${duration(r.measured_seconds)}</small>`}
            ${Object.entries(r.fuels || {}).map(([fuel,row])=>`<small>${t(fuel)} ≈ ${num(row.quantity,3)}
              ${fuel==="natural_gas"?"m³":"L"}${row.cost?` · ${num(row.cost)} ${escapeText(this._hass.config?.currency || "")}`:""}</small>`).join("")}
          ${gasForm(r)}</div>`).join("") || t("empty")}</div></div>`;
    } else {
      const records = s.services?.attributes.records || [];
      body = `${service}<div class="block"><h3>${t("records")}</h3><div class="log">${records.map(r =>
        `<div class="record"><div class="row"><b>${t(r.part)}</b><span>${num(r.hours)} h</span>
        </div><small>${date(r.time)}</small></div>`).join("") || t("empty")}</div></div>`;
    }
    const scroll = this.shadowRoot.querySelector(".log")?.scrollTop || 0;
    // Keep focus and unsaved readings across the 10-second HA updates.
    if (this.tab === "history" && this.editingEntity === s.starts?.entity_id &&
        this.shadowRoot.querySelector("details[open]")) {
      this.shadowRoot.querySelector("header").outerHTML = head;
      return;
    }
    this.editingEntity = s.starts?.entity_id;
    const graphKeys = ["power","frequency","run"].filter(k => s[k]);
    const graphIds = graphKeys.map(k => s[k].entity_id).join(",");
    if (this.tab === "graphs" && this.graph?.isConnected && this.graphIds === graphIds) {
      // Keep the native graph subscribed while the live output in the header changes.
      this.shadowRoot.querySelector("header").outerHTML = head;
      this.graph.hass = this._hass;
      return;
    }
    this.shadowRoot.innerHTML = `<style>${style}</style><ha-card>${head}<nav>${nav}</nav><section>${body}</section></ha-card>`;
    const log = this.shadowRoot.querySelector(".log");
    if (log) log.scrollTop = scroll;
    if (this.tab === "graphs" && window.loadCardHelpers && graphKeys.length) {
      const target = this.shadowRoot.querySelector("section");
      window.loadCardHelpers().then(helpers => {
        if (target !== this.shadowRoot.querySelector("section")) return;
        this.graph = helpers.createCardElement({
          type:"history-graph", hours_to_show:24,
          entities:graphKeys.map(k => ({entity:s[k].entity_id, name:t(k)})),
        });
        this.graphIds = graphIds;
        this.graph.hass = this._hass;
        target.replaceChildren(this.graph);
      }).catch(() => { target.textContent = t("needHA"); });
    }
  }
}
if (!customElements.get(tag)) {
  customElements.define(tag, GeneratorMonitorCard);
  window.customCards = window.customCards || [];
  window.customCards.push({type:tag, name:"Generator Monitor", preview:true,
    description:"Engine hours, output, fuel and service history."});
}

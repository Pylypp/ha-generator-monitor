"""Plain text for notify entities. No bot credentials or service-specific markup."""

_TEXT = {
    "en": {
        "cooling": "Time for a cooling break. Follow the manufacturer's instructions.",
        "cooling_repeat": "Cooling reminder: the generator is still running.",
        "mains": "Grid power is back and the generator is still running.",
        "discharge": "No grid. The battery is discharging while the generator runs. Check the AC input.",
        "unstable": "Generator frequency variation exceeds the configured limit.",
        "overload": "Generator load exceeds the configured limit. Check the load.",
        "oil": "Oil service is due.",
        "plug": "Spark plug service is due.",
        "run": "Runtime", "battery": "Battery", "total": "Engine hours",
    },
    "uk": {
        "cooling": "Час зробити перерву для охолодження за інструкцією виробника.",
        "cooling_repeat": "Нагадування про охолодження: генератор досі працює.",
        "mains": "Мережа є, а генератор досі працює.",
        "discharge": "Мережі немає. Генератор працює, але АКБ розряджається. Перевірте вхід інвертора.",
        "unstable": "Коливання частоти генератора перевищує заданий поріг.",
        "overload": "Перевищено поріг навантаження генератора. Перевірте навантаження.",
        "oil": "Час замінити оливу.",
        "plug": "Час замінити свічки запалювання.",
        "run": "Час роботи", "battery": "Заряд АКБ", "total": "Мотогодини",
    },
    "ru": {
        "cooling": "Пора сделать перерыв для охлаждения по инструкции производителя.",
        "cooling_repeat": "Напоминание об охлаждении: генератор всё ещё работает.",
        "mains": "Сеть есть, а генератор всё ещё работает.",
        "discharge": "Сети нет. Генератор работает, но АКБ разряжается. Проверьте вход инвертора.",
        "unstable": "Разброс частоты генератора превышает заданный порог.",
        "overload": "Превышен порог нагрузки генератора. Проверьте нагрузку.",
        "oil": "Пора заменить масло.",
        "plug": "Пора заменить свечи зажигания.",
        "run": "Время работы", "battery": "Заряд АКБ", "total": "Моточасы",
    },
}


def message(language, data):
    text = _TEXT.get(language.split("-")[0], _TEXT["en"])
    kind = data["kind"]
    lines = [f"{data['name']}: {text[kind]}"]
    if kind in ("oil", "plug"):
        lines.append(f"{text['total']}: {data['hours']:g}")
    else:
        hours, minutes = divmod(data["minutes"], 60)
        lines.append(f"{text['run']}: {hours}:{minutes:02d}")
        if data["soc"] is not None and 0 <= data["soc"] <= 100:
            lines.append(f"{text['battery']}: {data['soc']:g}%")
        if kind in ("mains", "discharge", "unstable") and data["frequency"] is not None:
            lines.append(f"{data['frequency']:g} Hz")
        if kind == "overload":
            lines.append(
                f"{data['watts']:.0f} / {data['rated_watts']:g} W ({data['load_percent']:.1f}%)"
            )
    return "\n".join(lines)

"""Render the local brand icons and HA's per-language translation files."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "generator_monitor"


def icons():
    """Portable generator in a tubular frame, with a bolt and two vents."""
    folder = COMPONENT / "brand"
    folder.mkdir(exist_ok=True)
    navy, amber, white = "#0D283C", "#FFB531", "#F2FCFF"
    image = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((32, 32, 991, 991), radius=216, fill=navy)
    draw.rounded_rectangle((344, 182, 680, 338), radius=46, outline=white, width=54)
    for x in (208, 676):
        draw.rounded_rectangle((x, 724, x + 140, 830), radius=24, fill=white)
    draw.rounded_rectangle((125, 284, 899, 776), radius=90, fill=navy, outline=white, width=54)
    draw.rounded_rectangle((214, 374, 810, 686), radius=38, fill=amber)
    draw.ellipse((247, 401, 505, 659), fill=navy)
    draw.polygon([(398, 427), (300, 546), (365, 546), (347, 633),
                  (451, 510), (386, 510)], fill=white)
    for y in (444, 512, 580):
        draw.rounded_rectangle((566, y, 754, y + 35), radius=17, fill=navy)
    for size, name in ((256, "icon.png"), (512, "icon@2x.png")):
        image.resize((size, size), Image.Resampling.LANCZOS).save(folder / name)


def translations():
    folder = COMPONENT / "translations"
    folder.mkdir(exist_ok=True)
    labels = json.loads(Path(__file__).with_name("labels.json").read_text(encoding="utf-8"))
    for index, lang in enumerate(("en", "uk", "ru")):
        def group(key):
            return {k: values[index] for k, values in labels[key].items()}

        text = group("text")
        action = group("action")
        form = {"title": text["title"], "description": text["description"], "data": group("inputs")}
        data = {
            "config": {
                "step": {"user": form, "reconfigure": form},
                "error": group("errors"),
                "abort": group("abort"),
            },
            "options": {
                "step": {"init": {"title": text["options"], "data": group("options")}},
                "error": {key: text[key] for key in ("after_first", "needs_rate", "gas_needs_power")},
            },
            "services": {
                "calibrate_gas": {
                    "name": action["name"],
                    "description": action["description"],
                    "fields": {
                        key: {"name": action[key], "description": action[f"{key}_description"]}
                        for key in ("start", "volume", "other", "exclude")
                    },
                }
            },
            "selector": {"fuel": {"options": group("fuel")}},
            "entity": {
                domain: {key: {"name": value} for key, value in group(domain).items()}
                for domain in ("sensor", "binary_sensor", "button", "number")
            },
        }
        (folder / f"{lang}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    icons()
    translations()

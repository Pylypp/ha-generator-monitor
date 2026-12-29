"""Local checks for files shipped by HACS and strings used in Home Assistant."""

from dataclasses import asdict
import json
from pathlib import Path

from PIL import Image
import pytest
import yaml

from custom_components.generator_monitor.const import DOMAIN, SOURCES
from custom_components.generator_monitor.engine import FUELS, Settings

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / DOMAIN


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_validation_is_manual_and_read_only():
    workflow = ROOT / ".github" / "workflows" / "validate.yml"
    config = yaml.load(workflow.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert set(config["on"]) == {"workflow_dispatch"}
    assert config["permissions"] == {"contents": "read"}
    assert set(config["jobs"]) == {"hacs", "hassfest"}
    assert config["jobs"]["hacs"]["steps"][0]["with"] == {
        "category": "integration", "comment": "false",
    }


def test_hacs_package():
    manifest = load(COMPONENT / "manifest.json")
    assert manifest["domain"] == DOMAIN
    assert manifest["name"] == load(ROOT / "hacs.json")["name"]
    assert manifest["config_flow"] is True
    assert all(manifest[k] for k in ("documentation", "issue_tracker", "codeowners", "version"))
    assert list((ROOT / "custom_components").glob("*/manifest.json")) == [COMPONENT / "manifest.json"]
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        with Image.open(COMPONENT / "brand" / name) as icon:
            assert icon.format == "PNG"
            assert icon.size == (size, size)
            icon.verify()


def test_dashboard_uses_bundled_card():
    config = yaml.safe_load((ROOT / "examples" / "dashboard.yaml").read_text())
    card = config["views"][0]["cards"][0]["type"]
    assert card == "custom:generator-monitor-card"
    assert (COMPONENT / f"{card.split(':')[1]}.js").is_file()


@pytest.mark.parametrize("locale", ["en", "uk", "ru"])
def test_translation_keys(locale):
    labels = load(COMPONENT / "translations" / f"{locale}.json")
    for step in ("user", "reconfigure"):
        inputs = labels["config"]["step"][step]["data"]
        assert set(inputs) == {*SOURCES, "name", "threshold", "notify"}
        assert all(inputs.values())
    assert set(labels["options"]["step"]["init"]["data"]) == set(asdict(Settings()))
    assert set(labels["selector"]["fuel"]["options"]) == set(FUELS)
    actions = yaml.safe_load((COMPONENT / "services.yaml").read_text())
    action = labels["services"]["calibrate_gas"]
    assert action["name"] and action["description"]
    assert set(action["fields"]) == set(actions["calibrate_gas"]["fields"])
    for domain, keys in {
        "sensor": {"total", "run", "last_start", "oil_left", "plug_left", "oil_date",
                   "plug_date", "span", "power", "frequency", "average", "peak", "load",
                   "energy", "run_energy", "gas_samples", "gas_rate", "starts", "starts_day", "starts_month",
                   "starts_year", "services", "fuel", "run_fuel", "fuel_cost", "run_fuel_cost"},
        "binary_sensor": {"running", "oil_due", "plug_due", "unstable", "overload"},
        "button": {"oil", "plug"},
        "number": {"meter", "oil_hours", "plug_hours"},
    }.items():
        assert set(labels["entity"][domain]) == keys
        assert all(labels["entity"][domain][key]["name"] for key in keys)

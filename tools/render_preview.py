"""Check offline card layouts and regenerate documentation screenshots with Chromium."""

import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CHROME = shlex.split(os.environ.get("CHROMIUM", "chromium --headless"))
SHOTS = {
    (800, "en", "overview"): "overview.png",
    (800, "en", "history"): "history.png",
    (390, "uk", "service"): "service.png",
    (800, "en", "gas"): "calibration.png",
}


def render(url, width, height, output="--dump-dom"):
    result = subprocess.run(
        [*CHROME, "--disable-background-networking", "--host-resolver-rules=MAP * ~NOTFOUND",
         "--disable-gpu", "--disable-software-rasterizer", "--hide-scrollbars",
         f"--window-size={width},{height}", output, url],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def main():
    base = (EXAMPLES / "preview.html").as_uri()
    if 'data-behavior="pass"' not in render(f"{base}?test", 800, 1000):
        raise RuntimeError("Card actions, gas readings, graph integration or generator selection failed")
    generated = 0
    for width in (340, 390, 800):
        for language in ("en", "uk", "ru"):
            for tab in ("overview", "history", "service", "gas"):
                query = "history&gas" if tab == "gas" else tab
                url = f"{base}?lang={language}&tab={query}"
                html = render(url, width, 1400)
                height = re.search(r'data-height="(\d+)"', html)
                if not height or 'data-result="pass"' not in html:
                    raise RuntimeError(f"Layout check failed at {width}px: {url}")
                filename = SHOTS.get((width, language, tab))
                if filename and (not sys.argv[1:] or filename in sys.argv[1:]):
                    render(url, width, int(height[1]), f"--screenshot={EXAMPLES / filename}")
                    generated += 1
    print(f"Card behavior verified with mock HA helpers, 36 layouts checked, {generated} screenshots generated")


if __name__ == "__main__":
    main()

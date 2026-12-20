#!/usr/bin/env python3
"""Capture screenshots of the local PantrySight web app (server must be running on port 8765).

Usage: python scripts/capture_ui.py
Writes docs/screenshots/*.png
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8765/"


def scan(page, sample):
    page.evaluate(f"window.pantrysight.selectSample('{sample}')")
    page.click("#scan")
    page.wait_for_function("window.pantrysight.last !== null && !document.getElementById('scan').disabled", timeout=180000)
    page.wait_for_timeout(300)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        page = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page.goto(URL)
        page.wait_for_selector(".samples button")
        page.screenshot(path=OUT / "00_start.png")

        scan(page, "01_oat_drink_clear.png")
        page.screenshot(path=OUT / "01_clear_oat_drink.png")

        scan(page, "02_yogurt_packed_and_use_by.png")
        page.screenshot(path=OUT / "02_yogurt_distractor_date.png")

        scan(page, "05_milk_cap_no_year.png")
        page.screenshot(path=OUT / "03_milk_expired_no_year.png")

        scan(page, "04_jam_ambiguous_date.png")
        page.screenshot(path=OUT / "04_jam_ambiguous_asks.png")
        page.fill("#corr", "2027-04-03")
        page.click("#applyCorr")
        page.wait_for_function("window.pantrysight.last && window.pantrysight.last.correction !== null && !document.getElementById('scan').disabled", timeout=180000)
        page.wait_for_timeout(300)
        page.screenshot(path=OUT / "05_jam_corrected_by_person.png")

        scan(page, "08_juice_cutoff_blurry.png")
        page.screenshot(path=OUT / "06_juice_cutoff_asks.png")

        scan(page, "10_cereal_front_no_date.png")
        page.screenshot(path=OUT / "07_cereal_no_date.png")
        b.close()
    for f in sorted(OUT.glob("*.png")):
        print(f)


if __name__ == "__main__":
    main()

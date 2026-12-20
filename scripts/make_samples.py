#!/usr/bin/env python3
"""Generate the synthetic PantrySight sample photos.

Every image is drawn procedurally with Pillow, so the repo ships no third-party
photos and nothing personal. Effects (rotation, blur, noise, glare, cropping,
low contrast dot-matrix stamps) imitate real phone photos of packaging.

Usage:  python scripts/make_samples.py
Writes: samples/*.png and samples/labels.json (ground truth)
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples"
F = "/usr/share/fonts/truetype/dejavu/"


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSansMono-Bold.ttf" if mono else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    return ImageFont.truetype(F + name, size)


def background(w: int, h: int, color=(168, 150, 128), seed: int = 0) -> Image.Image:
    """A wooden-table-like background with soft noise."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (w, h), color)
    px = img.load()
    for y in range(h):
        shade = int(10 * ((y * 7) % 23) / 23)
        for x in range(0, w, 2):
            n = rnd.randint(-7, 7) + shade
            for dx in (0, 1):
                if x + dx < w:
                    r, g, b = color
                    px[x + dx, y] = (max(0, r + n), max(0, g + n), max(0, b + n))
    return img


def paste_package(bg: Image.Image, pkg: Image.Image, angle: float, pos: tuple[int, int]) -> Image.Image:
    rot = pkg.convert("RGBA").rotate(angle, expand=True, resample=Image.BICUBIC)
    shadow = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    shadow.putalpha(rot.split()[3].point(lambda a: int(a * 0.35)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    bg = bg.convert("RGBA")
    bg.alpha_composite(shadow, (pos[0] + 8, pos[1] + 10))
    bg.alpha_composite(rot, pos)
    return bg.convert("RGB")


def noise(img: Image.Image, amount: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    px = img.load()
    w, h = img.size
    for _ in range(w * h // 6):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r, g, b = px[x, y]
        n = rnd.randint(-amount, amount)
        px[x, y] = (min(255, max(0, r + n)), min(255, max(0, g + n)), min(255, max(0, b + n)))
    return img


def vignette_light(img: Image.Image, strength: float = 0.25) -> Image.Image:
    w, h = img.size
    grad = Image.new("L", (w, h))
    gp = grad.load()
    for y in range(h):
        for x in range(w):
            d = ((x - w * 0.3) ** 2 + (y - h * 0.25) ** 2) ** 0.5 / (w * 0.9)
            gp[x, y] = int(255 * max(0.0, 1 - strength * d))
    return Image.composite(img, Image.new("RGB", img.size, (20, 20, 20)), grad)


# ---------------------------------------------------------------- packages

def carton_oat_milk() -> Image.Image:
    pkg = Image.new("RGB", (420, 640), (236, 226, 196))
    d = ImageDraw.Draw(pkg)
    d.polygon([(0, 60), (210, 0), (420, 60), (420, 90), (0, 90)], fill=(214, 200, 160))
    d.rectangle([0, 90, 420, 250], fill=(92, 132, 70))
    d.text((40, 120), "OATLY?", fill=(92, 132, 70))  # placeholder, overwritten below
    d.rectangle([0, 90, 420, 250], fill=(92, 132, 70))
    d.text((36, 110), "FIELD &", fill="white", font=font(52, True))
    d.text((36, 170), "OAT", fill="white", font=font(52, True))
    d.text((40, 280), "Oat Drink", fill=(50, 60, 40), font=font(44, True))
    d.text((40, 340), "Barista Edition  ·  1 L", fill=(80, 80, 70), font=font(26))
    d.rectangle([30, 440, 390, 560], outline=(90, 90, 80), width=3)
    d.text((50, 455), "BEST BEFORE", fill=(60, 60, 55), font=font(26))
    d.text((50, 495), "14/03/2027", fill=(30, 30, 30), font=font(44, mono=True))
    d.text((250, 500), "L2231", fill=(60, 60, 55), font=font(24, mono=True))
    return pkg


def yogurt_tub_label() -> Image.Image:
    pkg = Image.new("RGB", (560, 420), (250, 246, 236))
    d = ImageDraw.Draw(pkg)
    d.rectangle([0, 0, 560, 90], fill=(40, 90, 120))
    d.text((30, 22), "Green Valley", fill="white", font=font(42, True))
    d.text((30, 110), "Greek Style Yogurt", fill="black", font=font(36, True))
    d.text((30, 160), "Plain  ·  500 g", fill=(60, 60, 60), font=font(26))
    d.line([30, 205, 530, 205], fill=(150, 150, 150), width=2)
    rows = [("Ingredients", "milk, live cultures"), ("Storage", "keep refrigerated 2-6°C"),
            ("Packed on", "12/12/2026"), ("Use by", "26/12/2026"), ("Lot", "GY-4417")]
    y = 220
    for k, v in rows:
        d.text((30, y), k, fill=(90, 90, 90), font=font(22))
        d.text((230, y), v, fill="black", font=font(24, True))
        y += 38
    return pkg


def can_side() -> Image.Image:
    pkg = Image.new("RGB", (600, 380), (205, 210, 214))
    d = ImageDraw.Draw(pkg)
    d.rectangle([0, 0, 600, 380], outline=(120, 125, 130), width=6)
    d.rectangle([0, 40, 600, 150], fill=(170, 40, 40))
    d.text((40, 65), "CHICKPEAS", fill="white", font=font(60, True))
    d.text((40, 170), "in brine  ·  400 g", fill=(40, 40, 40), font=font(28))
    d.text((40, 230), "Best before end:", fill=(50, 50, 50), font=font(26))
    # dot-matrix ink-jet stamp, low contrast grey on metal
    d.text((60, 275), "06 2027   L0412 08:31", fill=(120, 124, 128), font=font(40, mono=True))
    return pkg


def jam_jar_label() -> Image.Image:
    pkg = Image.new("RGB", (460, 460), (255, 250, 235))
    d = ImageDraw.Draw(pkg)
    d.ellipse([10, 10, 450, 450], outline=(150, 60, 60), width=6)
    d.text((120, 90), "Home Style", fill=(120, 50, 50), font=font(34))
    d.text((95, 140), "STRAWBERRY", fill=(150, 40, 40), font=font(44, True))
    d.text((170, 200), "JAM", fill=(150, 40, 40), font=font(44, True))
    d.text((130, 280), "EXP 03/04/27", fill=(40, 40, 40), font=font(34, mono=True))
    d.text((150, 330), "340 g", fill=(80, 80, 80), font=font(24))
    return pkg


def milk_bottle_cap() -> Image.Image:
    pkg = Image.new("RGB", (520, 520), (235, 240, 245))
    d = ImageDraw.Draw(pkg)
    d.ellipse([20, 20, 500, 500], fill=(40, 80, 170))
    d.ellipse([60, 60, 460, 460], fill=(60, 100, 190))
    d.text((150, 150), "FRESH MILK", fill="white", font=font(34, True))
    d.text((135, 230), "USE BY 18 DEC", fill="white", font=font(40, True))
    d.text((200, 300), "3% fat", fill=(220, 230, 250), font=font(26))
    return pkg


def frozen_box() -> Image.Image:
    pkg = Image.new("RGB", (640, 440), (30, 70, 120))
    d = ImageDraw.Draw(pkg)
    d.text((40, 40), "Nordic Catch", fill=(200, 230, 255), font=font(36))
    d.text((40, 100), "Salmon Fillets", fill="white", font=font(56, True))
    d.text((40, 180), "2 portions  ·  250 g  ·  keep frozen", fill=(210, 225, 240), font=font(24))
    d.rectangle([30, 270, 610, 410], fill=(245, 245, 240))
    d.text((50, 285), "PROD 2026-05-02", fill=(40, 40, 40), font=font(26, mono=True))
    d.text((50, 330), "BEST BEFORE 2027-05-02", fill=(20, 20, 20), font=font(30, mono=True))
    return pkg


def bread_bag() -> Image.Image:
    pkg = Image.new("RGB", (520, 600), (222, 184, 120))
    d = ImageDraw.Draw(pkg)
    d.text((60, 60), "Bakery Lane", fill=(90, 50, 20), font=font(46, True))
    d.text((60, 130), "Wholemeal Bread", fill=(70, 40, 15), font=font(36))
    d.rectangle([50, 420, 470, 540], fill=(250, 245, 230))
    d.text((70, 435), "BEST BEFORE", fill=(60, 40, 20), font=font(26))
    d.text((70, 475), "22 DEC 2026", fill=(30, 20, 10), font=font(40, True))
    return pkg


def juice_carton_cut() -> Image.Image:
    pkg = Image.new("RGB", (460, 620), (245, 150, 40))
    d = ImageDraw.Draw(pkg)
    d.text((40, 60), "SUNRISE", fill="white", font=font(60, True))
    d.text((40, 140), "Orange Juice", fill=(80, 30, 0), font=font(40, True))
    d.text((40, 200), "Not from concentrate", fill=(90, 40, 0), font=font(24))
    d.rectangle([30, 470, 430, 580], fill=(255, 240, 210))
    d.text((50, 485), "BEST BEFORE 09/01/2027", fill=(40, 20, 0), font=font(30, True))
    d.text((50, 530), "LOT OJ-9921", fill=(60, 40, 0), font=font(24, mono=True))
    return pkg


def build() -> list[dict]:
    OUT.mkdir(exist_ok=True)
    items: list[dict] = []

    def save(name, img, **truth):
        img.save(OUT / name)
        items.append({"file": f"samples/{name}", **truth})

    # 1 clear carton
    bg = background(640, 860, seed=1)
    img = paste_package(bg, carton_oat_milk(), -3, (110, 110))
    img = vignette_light(noise(img, 6, 1))
    save("01_oat_drink_clear.png", img, product="Oat Drink", date_text="14/03/2027", date_type="best_before",
         iso="2027-03-14", ambiguous=False, difficulty="clear",
         note="Clear, front-facing carton with BEST BEFORE 14/03/2027 and lot L2231.")

    # 2 yogurt label with packed-on + use-by, rotated and slightly blurred
    bg = background(820, 700, (150, 150, 155), seed=2)
    img = paste_package(bg, yogurt_tub_label(), -7, (120, 130))
    img = img.filter(ImageFilter.GaussianBlur(1.1))
    img = vignette_light(noise(img, 8, 2))
    save("02_yogurt_packed_and_use_by.png", img, product="Greek Style Yogurt", date_text="26/12/2026",
         date_type="use_by", iso="2026-12-26", ambiguous=False, difficulty="distractor date",
         note="Two dates: 'Packed on 12/12/2026' and 'Use by 26/12/2026'. Slightly rotated and blurred.")

    # 3 dot-matrix low-contrast stamp on a can, month/year only
    bg = background(860, 640, (120, 110, 100), seed=3)
    img = paste_package(bg, can_side(), 4, (120, 120))
    img = img.filter(ImageFilter.GaussianBlur(1.4))
    img = vignette_light(noise(img, 10, 3), 0.3)
    save("03_chickpeas_dotmatrix_month_year.png", img, product="Chickpeas", date_text="06 2027",
         date_type="best_before", iso="2027-06-30", ambiguous=False, difficulty="low-contrast stamp",
         note="Low-contrast ink-jet stamp '06 2027' (month/year only) next to lot and time code.")

    # 4 ambiguous numeric date EXP 03/04/27
    bg = background(720, 720, (140, 120, 100), seed=4)
    img = paste_package(bg, jam_jar_label(), 8, (120, 120))
    img = vignette_light(noise(img, 6, 4))
    save("04_jam_ambiguous_date.png", img, product="Strawberry Jam", date_text="03/04/27", date_type="expiry",
         iso=None, ambiguous=True, difficulty="ambiguous day/month",
         note="'EXP 03/04/27' can be 3 April 2027 or 4 March 2027; needs a person to decide.")

    # 5 use by without a year
    bg = background(760, 760, (110, 120, 130), seed=5)
    img = paste_package(bg, milk_bottle_cap(), 0, (120, 120))
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    img = vignette_light(noise(img, 6, 5))
    save("05_milk_cap_no_year.png", img, product="Fresh Milk", date_text="18 DEC", date_type="use_by",
         iso="2026-12-18", ambiguous=False, difficulty="missing year",
         note="Bottle cap 'USE BY 18 DEC' with no year; the year must be inferred from the photo date.")

    # 6 ISO dates with production date distractor
    bg = background(900, 700, (90, 95, 105), seed=6)
    img = paste_package(bg, frozen_box(), -2, (120, 120))
    img = vignette_light(noise(img, 6, 6))
    save("06_frozen_salmon_iso_dates.png", img, product="Salmon Fillets", date_text="2027-05-02",
         date_type="best_before", iso="2027-05-02", ambiguous=False, difficulty="distractor date",
         note="'PROD 2026-05-02' and 'BEST BEFORE 2027-05-02' in ISO format.")

    # 7 text month, expires soon
    bg = background(760, 840, (160, 140, 110), seed=7)
    img = paste_package(bg, bread_bag(), 5, (110, 110))
    img = vignette_light(noise(img, 7, 7))
    save("07_bread_text_month.png", img, product="Wholemeal Bread", date_text="22 DEC 2026",
         date_type="best_before", iso="2026-12-22", ambiguous=False, difficulty="clear",
         note="'BEST BEFORE 22 DEC 2026'.")

    # 8 tricky: date cut off by the photo edge + blur
    bg = background(700, 860, (150, 130, 110), seed=8)
    img = paste_package(bg, juice_carton_cut(), -2, (120, 120))
    img = img.crop((0, 0, 470, 860)).filter(ImageFilter.GaussianBlur(2.0))
    img = vignette_light(noise(img, 10, 8), 0.3)
    save("08_juice_cutoff_blurry.png", img, product="Orange Juice", date_text="09/01/2027",
         date_type="best_before", iso="2027-01-09", ambiguous=False, difficulty="cut off and blurry",
         note="The date line runs off the right edge of the photo and the image is blurry.")

    # 9 tricky: heavy blur
    bg = background(640, 860, seed=9)
    img = paste_package(bg, carton_oat_milk(), 6, (110, 110))
    img = img.filter(ImageFilter.GaussianBlur(5.0))
    img = vignette_light(noise(img, 8, 9), 0.3)
    save("09_oat_drink_heavy_blur.png", img, product="Oat Drink", date_text="14/03/2027", date_type="best_before",
         iso="2027-03-14", ambiguous=False, difficulty="heavy blur",
         note="Same carton as 01 but heavily blurred, like a photo taken while moving.")

    # 10 no date visible: front of a box only
    pkg = Image.new("RGB", (520, 520), (240, 220, 120))
    d = ImageDraw.Draw(pkg)
    d.text((60, 120), "Golden", fill=(120, 70, 10), font=font(60, True))
    d.text((60, 200), "CORN FLAKES", fill=(150, 60, 10), font=font(52, True))
    d.text((60, 300), "High in fibre  ·  500 g", fill=(90, 60, 20), font=font(26))
    d.text((60, 420), "See side of pack for date", fill=(90, 60, 20), font=font(22))
    bg = background(760, 760, (130, 130, 120), seed=10)
    img = paste_package(bg, pkg, -4, (120, 120))
    img = vignette_light(noise(img, 6, 10))
    save("10_cereal_front_no_date.png", img, product="Corn Flakes", date_text=None, date_type=None,
         iso=None, ambiguous=False, difficulty="no date visible",
         note="Front of the box only; no date is visible, so the app should ask for another photo.")

    (OUT / "labels.json").write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")
    return items


if __name__ == "__main__":
    for it in build():
        print(it["file"], "-", it["difficulty"])

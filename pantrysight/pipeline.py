"""PantrySight pipeline: photo -> VisionPsy2 transcription -> date parsing -> status,
with an optional second look (crop + upscale) and a human correction step."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps

from . import vision
from .dates import EXPIRY_LABELS, analyse, apply_correction

STATUS_TEXT = {
    "ok": "Good to keep",
    "use_soon": "Use soon",
    "expired": "Past its date",
    "needs_confirmation": "Please check",
    "no_date_found": "No date found",
}


@dataclass
class ScanResult:
    image: str
    reference_date: str
    transcription: str
    model: dict
    reading: dict
    second_look: Optional[dict] = None
    correction: Optional[dict] = None
    final: dict = field(default_factory=dict)
    product_hint: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "image": self.image,
            "reference_date": self.reference_date,
            "product_hint": self.product_hint,
            "visionpsy2": {"transcription": self.transcription, **self.model},
            "reading_from_model_text": self.reading,
            "second_look": self.second_look,
            "correction": self.correction,
            "final": self.final,
        }


def product_hint(transcription: str) -> Optional[str]:
    """A rough product name: the first text line that is not a date or a date label."""
    label = re.compile("|".join(p for p, _ in EXPIRY_LABELS), re.I)
    for ln in transcription.splitlines():
        ln = ln.strip()
        if len(ln) < 3 or re.search(r"\d{2}", ln) or label.search(ln):
            continue
        if re.fullmatch(r"[\W\d]+", ln):
            continue
        return ln
    return None


def _date_region_crop(img: Image.Image) -> Image.Image:
    """Zoom into the lower half of the photo, where printed dates usually sit, and upscale 2x.

    This is a fixed, deterministic heuristic (no hidden data): many packages print the
    date near the bottom edge or on the lid seam.
    """
    w, h = img.size
    crop = img.crop((0, int(h * 0.45), w, h))
    crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
    return ImageOps.autocontrast(crop, cutoff=1)


def scan(image_path: str | Path, reference_date: Optional[dt.date] = None, soon_days: int = 3,
         second_look: bool = True, correction: Optional[str] = None) -> ScanResult:
    ref = reference_date or dt.date.today()
    img = Image.open(image_path).convert("RGB")
    tr = vision.transcribe(img)
    reading = analyse(tr.text, ref, soon_days)
    res = ScanResult(
        image=str(image_path), reference_date=ref.isoformat(), transcription=tr.text,
        model={"model_id": tr.model_id, "prompt": tr.prompt, "device": tr.device,
               "seconds": tr.seconds, "input_tokens": tr.input_tokens, "output_tokens": tr.output_tokens},
        reading=reading.to_dict(), product_hint=product_hint(tr.text),
    )
    current = reading
    # If the first reading is uncertain, look again at an enlarged crop before asking a person.
    if second_look and reading.status in ("needs_confirmation", "no_date_found"):
        crop = _date_region_crop(img)
        tr2 = vision.transcribe(crop)
        reading2 = analyse(tr2.text, ref, soon_days)
        res.second_look = {"crop": "lower 55% of the photo, upscaled 2x, autocontrast",
                           "transcription": tr2.text, "seconds": tr2.seconds, "reading": reading2.to_dict()}
        if reading2.status in ("ok", "use_soon", "expired") and reading.status == "no_date_found":
            current = reading2
        elif reading.status == "needs_confirmation" and reading2.status in ("ok", "use_soon", "expired") \
                and reading.chosen and reading2.chosen and not reading.chosen.get("ambiguous") \
                and str(reading2.chosen.get("text", "")).startswith(str(reading.chosen.get("text") or "\x00")):
            current = reading2
    if correction:
        res.correction = {"entered": correction}
        current = apply_correction(correction, ref, soon_days,
                                   (current.chosen or {}).get("date_type") if current.chosen else None)
    res.final = current.to_dict()
    res.final["status_text"] = STATUS_TEXT[current.status]
    return res

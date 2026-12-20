"""Run PantrySight over the sample set and write results/ (JSON per image + summary).

The expected outcomes live in samples/labels.json and are only read here, by the
checker, never by the pipeline.
"""
from __future__ import annotations

import datetime as dt
import json
import platform
from pathlib import Path

from .dates import analyse, apply_correction
from .pipeline import scan

ROOT = Path(__file__).resolve().parents[1]

# What a careful person would do when the app asks for confirmation (simulated corrections).
SIMULATED_CORRECTIONS = {
    "samples/04_jam_ambiguous_date.png": "2027-04-03",  # day-first convention used in Israel/Europe
    "samples/08_juice_cutoff_blurry.png": "2027-01-09",  # read from a second, complete photo
}


def expected_status(label: dict, ref: dt.date, soon_days: int = 3) -> str:
    if label.get("date_text") is None:
        return "no_date_found"
    if label.get("ambiguous"):
        return "needs_confirmation"
    if label["difficulty"] in ("cut off and blurry",):
        return "needs_confirmation"
    days = (dt.date.fromisoformat(label["iso"]) - ref).days
    return "expired" if days < 0 else ("use_soon" if days <= soon_days else "ok")


def run_batch(folder: Path, ref: dt.date, out: Path, soon_days: int = 3) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    (out / "per_image").mkdir(exist_ok=True)
    labels = json.loads((folder / "labels.json").read_text())
    rows = []
    from . import vision
    load_s = vision.load()
    for lab in labels:
        path = ROOT / lab["file"]
        res = scan(path, ref, soon_days).to_dict()
        model_status = res["reading_from_model_text"]["status"]
        auto_status = res["final"]["status"]
        corr = SIMULATED_CORRECTIONS.get(lab["file"])
        final_after = auto_status
        if corr and auto_status in ("needs_confirmation", "no_date_found"):
            final_after = apply_correction(corr, ref, soon_days).status
            res["simulated_person_correction"] = {"entered": corr, "status_after": final_after}
        exp = expected_status(lab, ref, soon_days)
        chosen = res["reading_from_model_text"].get("chosen") or {}
        row = {
            "image": lab["file"],
            "difficulty": lab["difficulty"],
            "expected_date_text": lab["date_text"],
            "expected_iso": lab["iso"],
            "expected_status": exp,
            "transcription": res["visionpsy2"]["transcription"],
            "model_seconds": res["visionpsy2"]["seconds"],
            "date_text_read": chosen.get("text"),
            "iso_read": chosen.get("iso"),
            "status_from_model_text": model_status,
            "status_after_second_look": auto_status,
            "simulated_correction": corr if (corr and auto_status in ("needs_confirmation", "no_date_found")) else None,
            "final_status": final_after,
            "safe_outcome": auto_status == exp,
            "date_correct": (chosen.get("iso") == lab["iso"]) if lab["iso"] and not lab.get("ambiguous") else None,
        }
        rows.append(row)
        (out / "per_image" / (Path(lab["file"]).stem + ".json")).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
        print(f"{lab['file']:45s} expected={exp:20s} got={auto_status:20s} final={final_after}")
    import torch, transformers
    summary = {
        "reference_date": ref.isoformat(),
        "device": f"{platform.processor() or 'x86_64'} CPU, {platform.machine()}, no GPU",
        "python": platform.python_version(),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "model": vision.MODEL_ID,
        "model_revision": "f394118eec4441c9a3f3e282402778f550ca8241",
        "model_load_seconds": round(load_s, 2),
        "images": len(rows),
        "safe_outcomes": sum(r["safe_outcome"] for r in rows),
        "rows": rows,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"safe outcomes: {summary['safe_outcomes']}/{len(rows)}")
    return summary

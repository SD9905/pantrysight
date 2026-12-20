"""PantrySight command line.

Examples:
  python -m pantrysight scan samples/01_oat_drink_clear.png --today 2026-12-20
  python -m pantrysight scan samples/04_jam_ambiguous_date.png --today 2026-12-20 --correct 2027-04-03
  python -m pantrysight batch samples --today 2026-12-20 --out results
  python -m pantrysight serve --port 8765
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from .pipeline import scan


def _date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def _print(res) -> None:
    d = res.to_dict()
    f = d["final"]
    print(f"Image:        {d['image']}")
    print(f"Product hint: {d['product_hint']}")
    print("--- VisionPsy2 transcription ---")
    print(d["visionpsy2"]["transcription"])
    if d["second_look"]:
        print("--- second look (enlarged lower crop) ---")
        print(d["second_look"]["transcription"])
    print("--- result ---")
    chosen = f.get("chosen") or {}
    print(f"Status: {f['status']} ({f['status_text']})  date: {chosen.get('iso')}  days left: {f.get('days_left')}")
    for r in f.get("reasons", []):
        print(f"  - {r}")
    if f.get("question"):
        print(f"  ? {f['question']}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="pantrysight", description="Read expiry dates from package photos with VisionPsy2 locally.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="scan one photo")
    s.add_argument("image")
    s.add_argument("--today", type=_date, default=None, help="reference date YYYY-MM-DD (default: today)")
    s.add_argument("--soon-days", type=int, default=3)
    s.add_argument("--correct", default=None, help="a date confirmed/corrected by a person, YYYY-MM-DD")
    s.add_argument("--no-second-look", action="store_true")
    s.add_argument("--json", action="store_true")

    b = sub.add_parser("batch", help="scan every image in a folder and write results")
    b.add_argument("folder")
    b.add_argument("--today", type=_date, default=None)
    b.add_argument("--soon-days", type=int, default=3)
    b.add_argument("--out", default="results")

    v = sub.add_parser("serve", help="start the local web app")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8765)

    a = p.parse_args(argv)
    if a.cmd == "scan":
        res = scan(a.image, a.today, a.soon_days, not a.no_second_look, a.correct)
        if a.json:
            print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
        else:
            _print(res)
        return 0
    if a.cmd == "batch":
        from .evaluate import run_batch
        run_batch(Path(a.folder), a.today or dt.date.today(), Path(a.out), a.soon_days)
        return 0
    if a.cmd == "serve":
        from .server import serve
        serve(a.host, a.port)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

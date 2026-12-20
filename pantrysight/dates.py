"""Deterministic parsing of expiry dates from VisionPsy2's transcription.

The vision model only *reads* the package. Everything after that - deciding
which printed date is the expiry date, normalising formats, spotting ambiguity
and computing the status - is plain, testable Python so mistakes are easy to
find and a person can correct them.
"""
from __future__ import annotations

import calendar
import datetime as dt
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

# Label phrases. Order matters: longer phrases first.
EXPIRY_LABELS = [
    (r"best\s*before(?:\s*end)?(?:\s*of)?", "best_before"),
    (r"best\s*by", "best_before"),
    (r"use\s*by", "use_by"),
    (r"use\s*before", "use_by"),
    (r"expiry(?:\s*date)?", "expiry"),
    (r"expires(?:\s*on)?", "expiry"),
    (r"exp\.?(?=\s*[:.]?\s*\d)", "expiry"),
    (r"sell\s*by", "sell_by"),
    (r"\bbb[e]?\b(?=\s*[:.]?\s*\d)", "best_before"),
]
DISTRACTOR_LABELS = r"(?:packed(?:\s*on)?|pack(?:aging)?\s*date|prod(?:uced)?(?:\s*on)?|production(?:\s*date)?|mfg|mfd|manufactured|lot|batch|batch\s*no)"

# Date patterns, most specific first.
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("iso", re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")),
    ("dmy_full", re.compile(r"(?<!\d)(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4}|\d{2})(?!\d)")),
    ("d_mon_y", re.compile(rf"(?<!\d)(\d{{1,2}})\s*[-.\s]?\s*({_MON})\.?,?\s*[-.\s]?\s*(\d{{4}}|\d{{2}})(?!\d)", re.I)),
    ("mon_d_y", re.compile(rf"\b({_MON})\.?\s*(\d{{1,2}}),?\s*(\d{{4}})\b", re.I)),
    ("mon_y", re.compile(rf"\b({_MON})\.?\s*[-/.\s]?\s*(\d{{4}}|\d{{2}})\b", re.I)),
    ("d_mon", re.compile(rf"(?<!\d)(\d{{1,2}})\s*({_MON})\b(?!\s*[-/.\s]?\s*\d)", re.I)),
    ("my", re.compile(r"(?<![\d/.\-])(\d{1,2})\s*[/.\-]\s*(\d{4}|\d{2})(?!\s*[/.\-]\s*\d)(?!\d)")),
    ("my_space", re.compile(r"(?<![\d/.\-])(\d{1,2})\s+(\d{4})(?![\d/.\-])")),
]
# A label followed by a date fragment that stops early, e.g. "BEST BEFORE 09/" at the photo edge.
CUTOFF = re.compile(r"(\d{1,4}\s*[/.\-])\s*$")


@dataclass
class DateCandidate:
    text: str
    kind: str  # full | month_year | day_month
    iso: Optional[str]
    precision: str  # day | month
    label: Optional[str]
    date_type: Optional[str]
    ambiguous: bool = False
    alternatives: list[str] = field(default_factory=list)
    inferred_year: bool = False
    line: str = ""
    distractor: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _year(y: str) -> int:
    y = int(y)
    return y + 2000 if y < 100 else y


def _safe_date(y: int, m: int, d: int) -> Optional[dt.date]:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def _label_before(line: str, start: int) -> tuple[Optional[str], bool]:
    """Return (date_type, is_distractor) for the label text preceding a date on the same line."""
    before = line[:start].lower()
    best_pos, best_type, best_distr = -1, None, False
    for pat, dtype in EXPIRY_LABELS:
        for m in re.finditer(pat, before):
            if m.start() > best_pos:
                best_pos, best_type, best_distr = m.start(), dtype, False
    for m in re.finditer(DISTRACTOR_LABELS, before):
        if m.start() > best_pos:
            best_pos, best_type, best_distr = m.start(), None, True
    return best_type, best_distr


def _infer_year(month: int, day: int, ref: dt.date) -> Optional[dt.date]:
    """Pick the year that puts day/month closest to the reference date (within +/- ~6 months)."""
    options = [d for y in (ref.year - 1, ref.year, ref.year + 1) if (d := _safe_date(y, month, day))]
    if not options:
        return None
    return min(options, key=lambda d: abs((d - ref).days))


def find_dates(transcription: str, ref: dt.date, day_first: bool = True) -> list[DateCandidate]:
    lines = [ln.strip() for ln in transcription.splitlines() if ln.strip()]
    # Merge a label-only line with the following line ("BEST BEFORE\n14/03/2027").
    merged: list[str] = []
    i = 0
    label_only = re.compile(r"^\s*(?:" + "|".join(p for p, _ in EXPIRY_LABELS) + r"|" + DISTRACTOR_LABELS + r")\s*[:.]?\s*$", re.I)
    while i < len(lines):
        if label_only.match(lines[i]) and i + 1 < len(lines):
            merged.append(lines[i].rstrip(" :.") + " " + lines[i + 1])
            i += 2
        else:
            merged.append(lines[i])
            i += 1

    found: list[DateCandidate] = []
    for line in merged:
        taken: list[tuple[int, int]] = []
        line_label_type, line_distr = _label_before(line, len(line))
        for kind, pat in PATTERNS:
            for m in pat.finditer(line):
                s, e = m.span()
                if any(not (e <= a or s >= b) for a, b in taken):
                    continue
                cand = _build(kind, m, ref, day_first)
                if cand is None:
                    continue
                taken.append((s, e))
                dtype, distr = _label_before(line, s)
                if dtype is None and not distr and line_label_type and len(taken) == 1:
                    dtype = line_label_type
                cand.label = dtype
                cand.date_type = dtype
                cand.distractor = distr
                cand.line = line
                found.append(cand)
    return found


def _build(kind: str, m: re.Match, ref: dt.date, day_first: bool) -> Optional[DateCandidate]:
    text = m.group(0).strip()
    if kind == "iso":
        y, mo, d = map(int, m.groups())
        date = _safe_date(y, mo, d)
        return DateCandidate(text, "full", date.isoformat(), "day", None, None) if date else None
    if kind == "dmy_full":
        a, b, y = int(m.group(1)), int(m.group(2)), _year(m.group(3))
        first, second = (a, b) if day_first else (b, a)
        primary = _safe_date(y, second, first)
        swapped = _safe_date(y, first, second)
        if primary is None and swapped is None:
            return None
        if primary is None:
            return DateCandidate(text, "full", swapped.isoformat(), "day", None, None)
        ambiguous = swapped is not None and swapped != primary and a <= 12 and b <= 12
        c = DateCandidate(text, "full", primary.isoformat(), "day", None, None, ambiguous=ambiguous)
        if ambiguous:
            c.alternatives = [swapped.isoformat()]
        return c
    if kind == "d_mon_y":
        d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()], _year(m.group(3))
        date = _safe_date(y, mo, d)
        return DateCandidate(text, "full", date.isoformat(), "day", None, None) if date else None
    if kind == "mon_d_y":
        mo, d, y = MONTHS[m.group(1).lower()], int(m.group(2)), int(m.group(3))
        date = _safe_date(y, mo, d)
        return DateCandidate(text, "full", date.isoformat(), "day", None, None) if date else None
    if kind == "mon_y":
        mo, y = MONTHS[m.group(1).lower()], _year(m.group(2))
        if not 1 <= mo <= 12:
            return None
        last = calendar.monthrange(y, mo)[1]
        return DateCandidate(text, "month_year", dt.date(y, mo, last).isoformat(), "month", None, None)
    if kind == "d_mon":
        d, mo = int(m.group(1)), MONTHS[m.group(2).lower()]
        date = _infer_year(mo, d, ref)
        return DateCandidate(text, "day_month", date.isoformat(), "day", None, None, inferred_year=True) if date else None
    if kind in ("my", "my_space"):
        mo, y = int(m.group(1)), _year(m.group(2))
        if not 1 <= mo <= 12 or not 2000 <= y <= 2099:
            return None
        last = calendar.monthrange(y, mo)[1]
        return DateCandidate(text, "month_year", dt.date(y, mo, last).isoformat(), "month", None, None)
    return None


def detect_cutoff(transcription: str) -> Optional[str]:
    """Return the truncated fragment if an expiry label is followed by an unfinished date."""
    text = transcription
    for pat, _ in EXPIRY_LABELS:
        for m in re.finditer(pat, text, re.I):
            tail = text[m.end():].splitlines()[0] if text[m.end():] else ""
            if not tail.strip() :
                rest = text[m.end():].lstrip("\n :")
                tail = rest.splitlines()[0] if rest else ""
            tail = tail.strip(" :")
            if tail and CUTOFF.search(tail) and not re.search(r"\d\s*[/.\-]\s*\d", tail):
                return tail
    return None


@dataclass
class ExpiryReading:
    status: str  # ok | use_soon | expired | needs_confirmation | no_date_found
    chosen: Optional[dict]
    candidates: list[dict]
    days_left: Optional[int]
    reasons: list[str]
    question: Optional[str]

    def to_dict(self) -> dict:
        return asdict(self)


def analyse(transcription: str, ref: dt.date, soon_days: int = 3, day_first: bool = True) -> ExpiryReading:
    cands = find_dates(transcription, ref, day_first)
    usable = [c for c in cands if not c.distractor]
    labelled = [c for c in usable if c.date_type]
    reasons: list[str] = []
    cutoff = detect_cutoff(transcription)

    chosen: Optional[DateCandidate] = None
    if labelled:
        chosen = labelled[0]
    elif len(usable) == 1:
        chosen = usable[0]
        reasons.append("The date has no printed label, so it was assumed to be the expiry date.")
    elif len(usable) > 1:
        reasons.append("Several unlabelled dates were found.")

    all_c = [c.to_dict() for c in cands]

    if cutoff and (chosen is None or chosen.kind != "full" or cutoff not in (chosen.text or "")):
        return ExpiryReading("needs_confirmation", chosen.to_dict() if chosen else None, all_c, None,
                             reasons + [f"The date looks cut off or incomplete ('{cutoff}')."],
                             "The date seems cut off in the photo. Please take another photo showing the full date, or type it in.")
    if chosen is None:
        if len(usable) > 1:
            return ExpiryReading("needs_confirmation", None, all_c, None, reasons,
                                 "More than one date was found and none is labelled. Which one is the expiry date?")
        return ExpiryReading("no_date_found", None, all_c, None,
                             reasons + ["No expiry, best-before or use-by date was found."],
                             "No date is visible. Try a photo of the side, bottom or lid of the package.")
    if chosen.ambiguous:
        opts = [chosen.iso] + chosen.alternatives
        pretty = " or ".join(dt.date.fromisoformat(o).strftime("%-d %B %Y") for o in opts)
        return ExpiryReading("needs_confirmation", chosen.to_dict(), all_c, None,
                             reasons + [f"'{chosen.text}' can be read as day/month or month/day."],
                             f"Is this {pretty}? Please confirm.")
    if chosen.inferred_year:
        reasons.append(f"No year was printed; {chosen.iso[:4]} was inferred from the photo date ({ref.isoformat()}).")
    if chosen.precision == "month":
        reasons.append("Only month and year were printed; the end of that month is used.")

    date = dt.date.fromisoformat(chosen.iso)
    days = (date - ref).days
    if days < 0:
        status = "expired"
    elif days <= soon_days:
        status = "use_soon"
    else:
        status = "ok"
    return ExpiryReading(status, chosen.to_dict(), all_c, days, reasons, None)


def apply_correction(iso: str, ref: dt.date, soon_days: int = 3, date_type: Optional[str] = None) -> ExpiryReading:
    """Recompute the status after a person confirms or corrects the date."""
    date = dt.date.fromisoformat(iso)
    days = (date - ref).days
    status = "expired" if days < 0 else ("use_soon" if days <= soon_days else "ok")
    chosen = DateCandidate(iso, "full", iso, "day", date_type, date_type).to_dict()
    chosen["corrected_by_person"] = True
    return ExpiryReading(status, chosen, [chosen], days, ["Date confirmed or corrected by a person."], None)

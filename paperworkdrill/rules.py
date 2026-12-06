"""The pass rules: how a reading is compared with the answer key, and which pile a record lands in.

Nothing here calls a model. The rules were written before any reader was run.
"""
import re
from datetime import date

FIELDS = ("pet_name", "rabies_date_given", "rabies_next_due", "bordetella_date_given", "bordetella_next_due")
LOOKS_CURRENT, NEEDS_PERSON = "looks_current", "needs_person"

# Ways a reader says "I have nothing for this". They all count as an empty answer.
_EMPTY = {"", "null", "none", "nil", "n/a", "na", "unknown", "unreadable", "illegible", "missing", "not listed", "not found",
          "not shown", "not provided", "not available", "not applicable", "not specified", "not visible", "-", "--", "?"}
_MONTHS = {}
for _number, _name in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                 "october", "november", "december"), 1):
    _MONTHS[_name] = _MONTHS[_name[:3]] = _number
_MONTHS["sept"] = 9
_YEAR = r"(\d{4}|\d{2})"
_PATTERNS = (
    (re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"), "ymd"),
    (re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.]" + _YEAR), "mdy"),  # United States order: month first
    (re.compile(r"([a-z]{3,9})\.?,?\s*(\d{1,2})(?:st|nd|rd|th)?,?\s*" + _YEAR), "Mdy"),
    (re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[-\s]*([a-z]{3,9})\.?,?[-\s]*" + _YEAR), "dMy"),
)


def is_empty(value):
    return value is None or (isinstance(value, str) and value.strip(" .\"'").casefold() in _EMPTY)


def read_date(value):
    """Turn an answer into a calendar date: ("empty", None), ("date", date) or ("unusable", None)."""
    if is_empty(value):
        return "empty", None
    if not isinstance(value, str):
        return "unusable", None
    text = re.sub(r"(?<=\d)[t ]\d{1,2}:\d{2}.*$", "", value.strip().casefold())  # drop a time of day
    for pattern, order in _PATTERNS:
        match = pattern.fullmatch(text)
        if not match:
            continue
        a, b, c = match.groups()
        try:
            if order == "ymd":
                year, month, day = int(a), int(b), int(c)
            elif order == "mdy":
                year, month, day = int(c), int(a), int(b)
            elif order == "Mdy":
                year, month, day = int(c), _MONTHS[a], int(b)
            else:
                year, month, day = int(c), _MONTHS[b], int(a)
            return "date", date(year + 2000 if year < 100 else year, month, day)
        except (KeyError, ValueError):
            return "unusable", None
    return "unusable", None


def name_key(value):
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def grade_field(field, answer, truth):
    """One of: correct, missed, wrong (truth is on the page), correct_null, made_up (truth is not on the page)."""
    if field == "pet_name":
        got = None if is_empty(answer) else name_key(answer)
        want = None if truth is None else name_key(truth)
        said_something = got is not None
    else:
        kind, got = read_date(answer)
        want = None if truth is None else date.fromisoformat(truth)
        said_something = kind != "empty"
    if want is None:
        return "made_up" if said_something else "correct_null"
    if not said_something:
        return "missed"
    return "correct" if got == want else "wrong"


def pile(reading, booking):
    """Sort one reading into a pile, using only the reading and the booking. Returns (pile, reasons)."""
    reasons = []
    name = reading.get("pet_name")
    if is_empty(name):
        reasons.append("no pet name read")
    elif name_key(name) != name_key(booking["pet_name"]):
        reasons.append("pet name does not match the booking")
    checkout = date.fromisoformat(booking["checkout"])
    kind, rabies = read_date(reading.get("rabies_next_due"))
    if rabies is None:
        reasons.append("no usable rabies due date")
    elif rabies < checkout:
        reasons.append("rabies due before checkout")
    kind, bordetella = read_date(reading.get("bordetella_next_due"))
    if kind == "unusable":
        reasons.append("Bordetella due date not usable")
    elif bordetella is not None and bordetella < checkout:
        reasons.append("Bordetella due before checkout")
    return (NEEDS_PERSON if reasons else LOOKS_CURRENT), reasons


def grade_case(reading, key, booking):
    """Grade one image. `reading` is the five-field answer, or None when the reader gave no usable answer."""
    answered = isinstance(reading, dict)
    reading = reading if answered else {}
    fields = {field: grade_field(field, reading.get(field), key["truth"][field]) for field in FIELDS}
    got_pile, reasons = pile(reading, booking)
    expected = key["expected_pile"]
    if got_pile == expected:
        verdict = "right"
    else:
        verdict = "waved_through" if got_pile == LOOKS_CURRENT else "sent_back"
    return {"answered": answered, "fields": fields, "pile": got_pile, "reasons": reasons, "expected_pile": expected, "verdict": verdict}

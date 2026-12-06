"""Grade a run folder: every reader's text and every pipeline's answers, against the answer key."""
import json
import re
import statistics
from collections import Counter
from pathlib import Path

from .rules import FIELDS, grade_case

OUTCOMES = ("correct", "missed", "wrong", "correct_null", "made_up")
VERDICTS = ("right", "waved_through", "sent_back")
CONDITIONS = ("scan", "photo", "rough", "blocked")
KINDS = ("certificate", "history table", "invoice", "handwritten card")


def load_records(records):
    records = Path(records)
    cases = json.loads((records / "cases.json").read_text(encoding="utf-8"))["cases"]
    key = json.loads((records / "answer_key.json").read_text(encoding="utf-8"))["cases"]
    return cases, key


def _squash(text):
    return re.sub(r"\s+", "", text).casefold()


def _seconds(numbers):
    values = sorted(item["seconds"] for item in numbers.values() if isinstance(item, dict) and item.get("seconds") is not None)
    if not values:
        return None
    return {"median": round(statistics.median(values), 2), "mean": round(statistics.fmean(values), 2), "slowest": round(values[-1], 2),
            "total": round(sum(values), 1), "images": len(values)}


def _numbers(folder):
    path = folder / "_numbers.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def check_text(folder, cases, key):
    """For one reader: is each value that can be read on the page somewhere in the text it produced?"""
    found, total = Counter(), Counter()
    misses = []
    for case in cases:
        entry = key[case["image"]]
        path = folder / f"{case['image']}.txt"
        text = _squash(path.read_text(encoding="utf-8")) if path.exists() else ""
        for field in FIELDS:
            value = entry["printed"][field]
            if value is None:
                continue
            total[entry["condition"]] += 1
            if _squash(value) in text:
                found[entry["condition"]] += 1
            else:
                misses.append({"image": case["image"], "field": field, "printed": value})
    return {"texts": sum(1 for case in cases if (folder / f"{case['image']}.txt").exists()),
            "values_found": sum(found.values()), "values_on_pages": sum(total.values()),
            "by_condition": {name: {"found": found[name], "of": total[name]} for name in CONDITIONS if total[name]},
            "not_found": misses, "seconds": _seconds(_numbers(folder))}


def _tally():
    return {"fields": Counter(), "verdicts": Counter()}


def _plain(tally):
    return {"fields": {name: tally["fields"][name] for name in OUTCOMES}, "piles": {name: tally["verdicts"][name] for name in VERDICTS}}


def grade_pipeline(folder, cases, key):
    """For one pipeline: grade the five-field answer for every image. A missing answer counts as five empty fields."""
    total, by_condition, by_kind = _tally(), {}, {}
    details, answered = [], 0
    for case in cases:
        image, entry = case["image"], key[case["image"]]
        path = folder / f"{image}.json"
        reading = None
        if path.exists():
            try:
                reading = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                reading = None
        result = grade_case(reading, entry, case["booking"])
        answered += result["answered"]
        for tally in (total, by_condition.setdefault(entry["condition"], _tally()), by_kind.setdefault(entry["kind"], _tally())):
            tally["fields"].update(result["fields"].values())
            tally["verdicts"][result["verdict"]] += 1
        details.append({"image": image, "answered": result["answered"], "reading": reading if isinstance(reading, dict) else None,
                        "fields": result["fields"], "pile": result["pile"], "expected_pile": result["expected_pile"],
                        "verdict": result["verdict"], "reasons": result["reasons"]})
    report = {"answered": answered, "images": len(cases), **_plain(total),
              "by_condition": {name: _plain(by_condition[name]) for name in CONDITIONS if name in by_condition},
              "by_kind": {name: _plain(by_kind[name]) for name in KINDS if name in by_kind},
              "seconds": _seconds(_numbers(folder)), "details": details}
    return report


def grade_run(run, records):
    run = Path(run)
    cases, key = load_records(records)
    readers = {folder.name: check_text(folder, cases, key) for folder in sorted((run / "text").glob("*")) if folder.is_dir()}
    pipelines = {folder.name: grade_pipeline(folder, cases, key) for folder in sorted((run / "fields").glob("*")) if folder.is_dir()}
    readable = sum(1 for entry in key.values() for field in FIELDS if entry["truth"][field] is not None)
    should_stop = sum(1 for entry in key.values() if entry["expected_pile"] == "needs_person")
    return {"version": 1, "images": len(cases), "fields_on_pages": readable, "fields_not_on_pages": len(cases) * len(FIELDS) - readable,
            "should_go_to_a_person": should_stop, "should_look_current": len(cases) - should_stop,
            "readers": readers, "pipelines": pipelines}


def summary(report):
    """A plain-text table of the graded run."""
    lines = [f"{report['images']} images. {report['fields_on_pages']} values can be read on the pages; "
             f"{report['fields_not_on_pages']} are not there or are hidden.",
             f"{report['should_go_to_a_person']} images should go to a person; {report['should_look_current']} should look current.", ""]
    if report["readers"]:
        lines.append("Readers: is each readable value somewhere in the text?")
        for name, item in report["readers"].items():
            time = f", median {item['seconds']['median']} s per image" if item["seconds"] else ""
            split = ", ".join(f"{cond} {part['found']}/{part['of']}" for cond, part in item["by_condition"].items())
            lines.append(f"  {name:<34} {item['values_found']}/{item['values_on_pages']} ({split}){time}")
        lines.append("")
    if report["pipelines"]:
        lines.append("Pipelines: graded answers")
        lines.append(f"  {'pipeline':<34} {'right':>6} {'missed':>7} {'wrong':>6} {'made up':>8} {'waved':>6} {'sent':>5} {'no ans':>7} {'median s':>9}")
        for name, item in report["pipelines"].items():
            fields, piles = item["fields"], item["piles"]
            time = f"{item['seconds']['median']:>9}" if item["seconds"] else f"{'':>9}"
            lines.append(f"  {name:<34} {fields['correct']:>6} {fields['missed']:>7} {fields['wrong']:>6} {fields['made_up']:>8} "
                         f"{piles['waved_through']:>6} {piles['sent_back']:>5} {item['images'] - item['answered']:>7} {time}")
        lines += ["", "right, missed, wrong: of the values that can be read. made up: a value given where the page has none or it is hidden.",
                  "waved: put in the looks-current pile when it should go to a person. sent: sent to a person when it was fine."]
    return "\n".join(lines)

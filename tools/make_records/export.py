"""Write the test set that ships in records/: the photos, the bookings and the answer key.

usage: python3 export.py <build dir> <photo out dir> <records dir>
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from paperworkdrill.rules import FIELDS, pile  # noqa: E402

build, out, records = (Path(arg) for arg in sys.argv[1:4])
manifest = json.loads((out / "manifest_full.json").read_text())
KINDS = {"cert": "certificate", "table": "history table", "invoice": "invoice", "card": "handwritten card"}
BLOCKS = {"glare": "glare", "thumb": "thumb", "note": "sticky note", "receipt": "receipt on top", "cut off": "cut off"}
DOCUMENTS = {
    "c01": "Rabies certificate in a formal layout.",
    "c02": "Rabies certificate with dates written as Nov 18, 2025. The vaccine ran out before the stay.",
    "c03": "Rabies certificate as a boxed form. The vaccine runs out during the stay.",
    "c04": "Rabies certificate in typewriter print with dates written as 09-Feb-2026.",
    "c05": "Half-page rabies slip. The paper is for Duke and the booking is for Daisy.",
    "t01": "Vaccination history table with four vaccines.",
    "t02": "Typewriter-print history. Rabies ran out in January; the rows around it are current.",
    "t03": "Letter with a small table and two-digit years. Bordetella ran out in October.",
    "t04": "Vaccination history table with an overdue flu row that is not graded.",
    "i01": "Invoice. The due dates are in a reminders box at the bottom.",
    "i02": "Invoice with no vaccines on it, only other dates.",
    "h01": "Handwritten card in blue ink.",
    "h02": "Handwritten card in black ink. Rabies ran out on December 1.",
    "h03": "Handwritten card with dates written as Jan 9 2026.",
}


def printed(document):
    """The characters on the page for each graded field, as a person would type them."""
    page = (build / "html" / f"{document}.html").read_text()
    found = {}
    for field in FIELDS:
        match = re.search(r"<span data-f=['\"]%s['\"][^>]*>(.*?)</span>" % field, page, flags=re.S)
        found[field] = html.unescape(re.sub(r"<[^>]+>", "", match.group(1))).strip() if match else None
    return found


(records / "photos").mkdir(parents=True, exist_ok=True)
(records / "print").mkdir(parents=True, exist_ok=True)
cases, key = [], {}
for item in manifest:
    shutil.copyfile(out / item["file"], records / item["file"])
    cases.append({"image": item["image"], "file": item["file"], "booking": item["booking"]})
    expected, reasons = pile(item["truth"], item["booking"])
    on_page = printed(item["doc"])
    key[item["image"]] = {
        "document": item["doc"], "kind": KINDS[item["kind"]], "condition": item["condition"],
        "blocked_by": BLOCKS.get(item["blocked_by"]), "hidden_fields": item["hidden_fields"], "turned_degrees": item["turned"],
        "truth": item["truth"],
        "printed": {field: (None if field in item["hidden_fields"] else on_page[field]) for field in FIELDS},
        "expected_pile": expected, "why": reasons,
        "field_outlines": item["field_quads"],
    }
for document in DOCUMENTS:
    shutil.copyfile(build / "pages" / f"{document}.pdf", records / "print" / f"{document}.pdf")
note = "Every clinic, person, pet, address, phone number and lot number here is invented. The photos are simulated, not taken with a camera."
(records / "cases.json").write_text(json.dumps({"version": 1, "note": note, "cases": cases}, indent=1) + "\n")
(records / "answer_key.json").write_text(json.dumps({"version": 1, "note": note, "fields": list(FIELDS), "documents": DOCUMENTS, "cases": key}, indent=1) + "\n")
print(len(cases), "cases;", sum(1 for k in key.values() if k["expected_pile"] == "looks_current"), "look current")

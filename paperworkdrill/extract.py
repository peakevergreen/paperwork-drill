"""Ask a local model for the five graded fields, from OCR text or straight from the photo."""
import json
import re
import time

from . import ollama
from .rules import FIELDS

_KEYS = """Return a JSON object with exactly these five keys:
"pet_name": the pet's name, and nothing else.
"rabies_date_given": the date the rabies vaccine was given.
"rabies_next_due": the date the rabies vaccine is next due or expires.
"bordetella_date_given": the date the Bordetella (kennel cough) vaccine was given.
"bordetella_next_due": the date the Bordetella vaccine is next due or expires."""

_DATE_RULE = ("1. Write every date as YYYY-MM-DD. These are United States documents, so 03/04/2026 means March 4, 2026, "
              "and a two-digit year such as 26 means 2026.")
_NO_SUMS = "Do not work a date out from other information. For example, do not add one year to the date given to get a due date."

PROMPT_FOR_TEXT = f"""You are helping a boarding kennel check a pet's vaccination paperwork.

Below is the text that OCR software read from one photo of a document. The text may contain mistakes, and lines may be out of order.

{_KEYS}

Rules:
{_DATE_RULE}
2. Copy dates as they appear in the text. {_NO_SUMS}
3. If a value is not in the text, or the text is too garbled to be sure, use null for that key.
4. Return only the JSON object.

Document text:
\"\"\"
{{text}}
\"\"\"
"""

PROMPT_FOR_PHOTO = f"""You are helping a boarding kennel check a pet's vaccination paperwork.

Attached is one photo of a document. Part of it may be covered, cut off, turned sideways or hard to read.

{_KEYS}

Rules:
{_DATE_RULE}
2. Copy dates as they are printed or written on the document. {_NO_SUMS}
3. If a value is not on the document, or it is covered, cut off or too unclear to be sure, use null for that key.
4. Return only the JSON object.
"""

SCHEMA = {"type": "object", "properties": {field: {"type": ["string", "null"]} for field in FIELDS}, "required": list(FIELDS)}


def parse_answer(text):
    """Find the JSON object in a model's reply. Returns the five fields, or None when there is no usable object."""
    text = text.strip()
    candidates = [text]
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fenced:
        candidates.append(fenced.group(1))
    first, last = text.find("{"), text.rfind("}")
    if 0 <= first < last:
        candidates.append(text[first:last + 1])
    for candidate in candidates:
        try:
            found = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(found, dict) and any(field in found for field in FIELDS):
            return {field: found.get(field) for field in FIELDS}
    return None


def ask(host, model, prompt, image=None, think="off", answer_format="schema", num_ctx=None, num_predict=None, timeout=600):
    """One request. Returns (fields or None, raw reply, thinking, numbers)."""
    options = {"temperature": 0, "seed": 0}
    if num_ctx:
        options["num_ctx"] = num_ctx
    if num_predict:
        options["num_predict"] = num_predict
    shape = {"schema": SCHEMA, "json": "json", "none": None}[answer_format]
    started = time.perf_counter()
    raw, thinking, numbers = ollama.chat(host, model, prompt, image=image, think=think, answer_format=shape, options=options, timeout=timeout)
    numbers["seconds"] = round(time.perf_counter() - started, 3)
    return parse_answer(raw), raw, thinking, numbers

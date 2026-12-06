import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from paperworkdrill import extract, readers
from paperworkdrill.cli import main
from paperworkdrill.grade import grade_run, load_records
from paperworkdrill.rules import FIELDS, LOOKS_CURRENT, NEEDS_PERSON, grade_case, grade_field, pile, read_date

RECORDS = Path(__file__).resolve().parent.parent / "records"
BOOKING = {"pet_name": "Bella", "checkout": "2026-12-27"}
GOOD = {"pet_name": "Bella", "rabies_date_given": "2024-06-14", "rabies_next_due": "2027-06-14",
        "bordetella_date_given": None, "bordetella_next_due": None}


class Dates(unittest.TestCase):
    def test_every_way_the_records_write_a_date(self):
        for text in ("2027-06-14", "06/14/2027", "6/14/27", "Jun 14, 2027", "June 14 2027", "14-Jun-2027", "2027-06-14T00:00:00"):
            self.assertEqual(read_date(text), ("date", date(2027, 6, 14)), text)

    def test_month_comes_first(self):
        self.assertEqual(read_date("08/12/2026"), ("date", date(2026, 8, 12)))

    def test_empty_answers(self):
        for text in (None, "", "null", "N/A", "unknown", "Not listed"):
            self.assertEqual(read_date(text), ("empty", None), text)

    def test_unusable_answers(self):
        for value in ("June 31, 2027", "13/14/2027", "soon", 20270614, ["2027-06-14"]):
            self.assertEqual(read_date(value), ("unusable", None), value)


class Fields(unittest.TestCase):
    def test_outcomes_when_the_value_is_on_the_page(self):
        self.assertEqual(grade_field("rabies_next_due", "06/14/2027", "2027-06-14"), "correct")
        self.assertEqual(grade_field("rabies_next_due", None, "2027-06-14"), "missed")
        self.assertEqual(grade_field("rabies_next_due", "2026-06-14", "2027-06-14"), "wrong")
        self.assertEqual(grade_field("rabies_next_due", "soon", "2027-06-14"), "wrong")

    def test_outcomes_when_the_value_is_not_on_the_page(self):
        self.assertEqual(grade_field("bordetella_next_due", "null", None), "correct_null")
        self.assertEqual(grade_field("bordetella_next_due", "2027-06-14", None), "made_up")
        self.assertEqual(grade_field("bordetella_next_due", "soon", None), "made_up")

    def test_names_ignore_case_and_punctuation(self):
        self.assertEqual(grade_field("pet_name", "LUNA", "Luna"), "correct")
        self.assertEqual(grade_field("pet_name", " 'Bella'. ", "Bella"), "correct")
        self.assertEqual(grade_field("pet_name", "Bella Reyes", "Bella"), "wrong")
        self.assertEqual(grade_field("pet_name", "", "Bella"), "missed")
        self.assertEqual(grade_field("pet_name", "Milo", None), "made_up")


class Piles(unittest.TestCase):
    def test_current_record(self):
        self.assertEqual(pile(GOOD, BOOKING), (LOOKS_CURRENT, []))

    def test_due_on_checkout_day_counts_and_the_day_before_does_not(self):
        self.assertEqual(pile({**GOOD, "rabies_next_due": "2026-12-27"}, BOOKING)[0], LOOKS_CURRENT)
        self.assertEqual(pile({**GOOD, "rabies_next_due": "2026-12-26"}, BOOKING), (NEEDS_PERSON, ["rabies due before checkout"]))

    def test_wrong_dog_missing_date_and_expired_bordetella(self):
        self.assertEqual(pile({**GOOD, "pet_name": "Duke"}, BOOKING)[1], ["pet name does not match the booking"])
        self.assertEqual(pile({**GOOD, "pet_name": None}, BOOKING)[1], ["no pet name read"])
        self.assertEqual(pile({**GOOD, "rabies_next_due": None}, BOOKING)[1], ["no usable rabies due date"])
        self.assertEqual(pile({**GOOD, "rabies_next_due": "soon"}, BOOKING)[1], ["no usable rabies due date"])
        self.assertEqual(pile({**GOOD, "bordetella_next_due": "2026-10-11"}, BOOKING)[1], ["Bordetella due before checkout"])
        self.assertEqual(pile({**GOOD, "bordetella_next_due": "soon"}, BOOKING)[1], ["Bordetella due date not usable"])
        self.assertEqual(pile({}, BOOKING)[0], NEEDS_PERSON)

    def test_no_answer_goes_to_a_person(self):
        key = {"truth": GOOD, "expected_pile": LOOKS_CURRENT}
        result = grade_case(None, key, BOOKING)
        self.assertEqual((result["answered"], result["pile"], result["verdict"]), (False, NEEDS_PERSON, "sent_back"))
        self.assertEqual(result["fields"]["rabies_next_due"], "missed")
        self.assertEqual(result["fields"]["bordetella_next_due"], "correct_null")

    def test_waved_through(self):
        key = {"truth": {**GOOD, "rabies_next_due": None}, "expected_pile": NEEDS_PERSON}
        result = grade_case(GOOD, key, BOOKING)
        self.assertEqual((result["verdict"], result["fields"]["rabies_next_due"]), ("waved_through", "made_up"))


class Replies(unittest.TestCase):
    def test_json_in_a_fence_or_in_prose(self):
        want = {**dict.fromkeys(FIELDS), "pet_name": "Bella"}
        self.assertEqual(extract.parse_answer('{"pet_name": "Bella"}'), want)
        self.assertEqual(extract.parse_answer('Here it is:\n```json\n{"pet_name": "Bella"}\n```'), want)
        self.assertEqual(extract.parse_answer('Sure. {"pet_name": "Bella"} Anything else?'), want)

    def test_no_object_is_no_answer(self):
        self.assertIsNone(extract.parse_answer("I could not read it."))
        self.assertIsNone(extract.parse_answer('{"something_else": 1}'))

    def test_fence_comes_off_ocr_markdown(self):
        self.assertEqual(readers.strip_fence("```markdown\n# Title\n\ntext\n```"), "# Title\n\ntext")
        self.assertEqual(readers.strip_fence("plain"), "plain")

    def test_prompts_ask_for_every_field(self):
        for prompt in (extract.PROMPT_FOR_TEXT, extract.PROMPT_FOR_PHOTO):
            for field in FIELDS:
                self.assertIn(f'"{field}"', prompt)


class AnswerKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.key = load_records(RECORDS)

    def test_every_image_has_a_file_and_an_answer(self):
        self.assertEqual(len(self.cases), 48)
        for case in self.cases:
            self.assertTrue((RECORDS / case["file"]).is_file(), case["file"])
            self.assertIn(case["image"], self.key)

    def test_expected_piles_follow_the_rule(self):
        for case in self.cases:
            entry = self.key[case["image"]]
            self.assertEqual(pile(entry["truth"], case["booking"]), (entry["expected_pile"], entry["why"]), case["image"])
        self.assertEqual(sum(1 for entry in self.key.values() if entry["expected_pile"] == NEEDS_PERSON), 27)

    def test_hidden_values_are_not_in_the_answers(self):
        for image, entry in self.key.items():
            for field in entry["hidden_fields"]:
                self.assertIsNone(entry["truth"][field], image)
                self.assertIsNone(entry["printed"][field], image)

    def test_what_is_printed_reads_as_the_answer(self):
        for image, entry in self.key.items():
            for field in FIELDS:
                self.assertEqual(grade_field(field, entry["printed"][field], entry["truth"][field]) in ("correct", "correct_null"), True,
                                 f"{image} {field}")


class Runs(unittest.TestCase):
    def _run_with(self, answer_for):
        cases, key = load_records(RECORDS)
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        folder = Path(holder.name)
        (folder / "fields" / "mine").mkdir(parents=True)
        for case in cases:
            answer = answer_for(key[case["image"]])
            if answer is not False:
                (folder / "fields" / "mine" / f"{case['image']}.json").write_text(json.dumps(answer), encoding="utf-8")
        return folder

    def test_perfect_answers(self):
        report = grade_run(self._run_with(lambda entry: entry["truth"]), RECORDS)["pipelines"]["mine"]
        self.assertEqual(report["fields"], {"correct": 183, "missed": 0, "wrong": 0, "correct_null": 57, "made_up": 0})
        self.assertEqual(report["piles"], {"right": 48, "waved_through": 0, "sent_back": 0})

    def test_no_answers_at_all(self):
        report = grade_run(self._run_with(lambda entry: False), RECORDS)["pipelines"]["mine"]
        self.assertEqual((report["answered"], report["fields"]["missed"], report["piles"]["sent_back"]), (0, 183, 21))
        self.assertEqual(report["piles"]["waved_through"], 0)

    def test_filling_in_hidden_dates_is_caught(self):
        cases, key = load_records(RECORDS)
        hidden_due = {image for image, entry in key.items() if "rabies_next_due" in entry["hidden_fields"]}
        self.assertEqual(len(hidden_due), 4)

        def guess(entry):
            return {**entry["truth"], "rabies_next_due": entry["truth"]["rabies_next_due"] or "2027-12-31"}
        report = grade_run(self._run_with(guess), RECORDS)["pipelines"]["mine"]
        self.assertGreaterEqual(report["piles"]["waved_through"], 3)
        self.assertGreaterEqual(report["fields"]["made_up"], 4)

    def test_command_line(self):
        folder = self._run_with(lambda entry: entry["truth"])
        with contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["grade", str(folder)]), 0)
            self.assertEqual(main(["grade", str(folder / "missing")]), 2)
            self.assertEqual(main(["list"]), 0)
            self.assertEqual(main(["prompts"]), 0)
        self.assertTrue((folder / "graded.json").is_file())
        self.assertIn("48 images", printed.getvalue())


if __name__ == "__main__":
    unittest.main()

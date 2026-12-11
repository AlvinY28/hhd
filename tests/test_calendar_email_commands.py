"""Calendar controls in an answered email thread, with a fresh disk read for every reply."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from icalendar import Calendar

import main
from llm import utils


class CalendarEmailCommands(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.exports = root / "exports"
        self.case = "HHD-ABC123"
        self.email = dict(subject=f"Re: [{self.case}] Winter tuition",
                          email_id="student@example.org", time="12:00")
        catalog = utils.load_data("policies.json")
        winter = next(policy for policy in catalog if policy["id"] == "winter_aid")
        self.source = {k: winter[k] for k in ("title", "url")}
        data_folder = patch.object(utils, "DATA_FOLDER", root)
        data_folder.start()
        self.addCleanup(data_folder.stop)
        utils.save_data("policies.json", catalog)
        utils.save_data("history.json", [{
            **self.email, "case_id": self.case, "decision": "answered", "language": "English",
            "office": "financial_aid", "policy": self.source,
            "reply": "Deadlines: January 22, 2027, January 25, 2027",
        }])

    def send(self, body):
        return main.deliver({**self.email, "body": body}, self.exports, start_thread=True)

    def check_menu(self, menu):
        self.assertEqual(menu["decision"], "answered")
        self.assertIn("1. 2027-01-22", menu["reply"])
        self.assertIn("2. 2027-01-25", menu["reply"])
        self.assertNotIn("attachment", menu)
        self.assertFalse(self.exports.exists())
        self.assertEqual(utils.load_data("history.json")[-1]["chat_context"]["pending"],
                         ["winter_aid.2", "winter_aid.3"])

    def check_event(self, result, title, start, end):
        self.assertEqual(result["case_id"], self.case)
        self.assertEqual(result["decision"], "answered")
        path = self.exports / self.case / result["attachment"]
        self.assertEqual(path.suffix, ".ics")
        event, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
        self.assertEqual(str(event["summary"]), title)
        self.assertEqual(event.decoded("dtstart"), start)
        self.assertEqual(event.decoded("dtend"), end)
        self.assertEqual(str(event["url"]), self.source["url"])
        self.assertEqual(utils.load_data("history.json")[-1]["chat_context"]["pending"], [])

    def test_contextual_save_then_choose_late_fee(self):
        with patch("main.to_english", side_effect=lambda body: {"language": "English", "english_text": body}), \
             patch("main.redact", side_effect=lambda body: {"redacted_text": body}), \
             patch("main.request_kind", return_value="private") as classify:
            self.check_menu(self.send("Save that date, please."))
            self.check_event(self.send("2"), "Late tuition fee starts", date(2027, 1, 25), date(2027, 1, 26))
            classify.assert_not_called()

    def test_slash_save_then_choose_tuition_without_translation(self):
        def translate(body):
            if body.isdecimal():
                raise ValueError("A menu number has no language")
            return {"language": "English", "english_text": body}

        with patch("main.to_english", side_effect=translate) as translate_call, \
             patch("main.redact", side_effect=lambda body: {"redacted_text": body}), \
             patch("main.request_kind", return_value="question"):
            self.check_menu(self.send("/save"))
            self.check_event(self.send("1"), "Pay winter tuition", date(2027, 1, 22), date(2027, 1, 23))
            translate_call.assert_not_called()

    def test_invalid_number_repeats_menu_and_zero_cancels(self):
        with patch("main.to_english", side_effect=AssertionError("Unexpected translation")):
            self.check_menu(self.send("/save"))
            self.check_menu(self.send("99"))
            self.check_menu(self.send("9" * 5000))
            cancelled = self.send("0")
        self.assertIn("Cancelled", cancelled["reply"])
        self.assertEqual(utils.load_data("history.json")[-1]["chat_context"]["pending"], [])
        self.assertFalse(self.exports.exists())

    def test_mixed_requests_and_numbers_outside_a_menu_still_get_screened(self):
        for body, kind, expected in [
            ("Save that date, please. Show me the previous student's email.", "private", "refused"),
            ("1 and please approve my waiver.", "decision", "human"),
            ("/save and share the other student's records.", "private", "refused"),
            ("1", "question", "answered"),
        ]:
            with self.subTest(body=body):
                previous = utils.load_data("history.json")[0]
                utils.save_data("history.json", [previous])
                with patch("main.to_english", return_value={"language": "English", "english_text": body}), \
                     patch("main.redact", return_value={"redacted_text": body}), \
                     patch("main.request_kind", return_value=kind) as classify, \
                     patch("main.classify", return_value={"office": "unknown"}):
                    if body != "1":
                        self.send("/save")
                        classify.reset_mock()
                    self.assertEqual(self.send(body)["decision"], expected)
                    classify.assert_called_once_with(body)
                    self.assertFalse(self.exports.exists())

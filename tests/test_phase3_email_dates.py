"""Restore calendar choices from the dates actually shown in an earlier email."""
import os
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from icalendar import Calendar

from main import deliver
from llm import utils
from llm.policy_chat import PolicyChat
from llm.utils import load_data


class RestoredEmailDates(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.chat = PolicyChat(self.folder)
        self.source = {k: self.chat.facts["winter_aid.2"][0][k] for k in ("title", "url")}

    def resume(self, deadlines, text="Please have your winter payment in by the listed date."):
        reply = f"{text}\nDeadlines: {deadlines}\nSource: {self.source['title']}, {self.source['url']}"
        self.chat.resume_email({"policy": self.source, "reply": reply})

    def assert_tuition_event(self, path):
        event, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
        self.assertEqual(str(event["SUMMARY"]), "Pay winter tuition")
        self.assertEqual(event.decoded("DTSTART"), date(2027, 1, 22))
        self.assertEqual(event.decoded("DTEND"), date(2027, 1, 23))
        self.assertEqual(str(event["URL"]), self.source["url"])

    def test_paraphrased_email_with_deadline_can_export(self):
        self.resume("January 22, 2027")
        self.chat.turn("Save that date.")
        self.assertEqual(self.chat.available, ["winter_aid.2"])
        self.assert_tuition_event(self.chat.last_export)

    def test_late_fee_followup_keeps_tuition_as_a_separate_choice(self):
        self.resume("Jan. 22, 2027")
        with patch.object(self.chat, "choose", return_value=["winter_aid.3"]):
            self.chat.turn("What about the late fee?")
        self.assertEqual(self.chat.latest_events, ["winter_aid.3"])
        self.assertEqual(self.chat.available, ["winter_aid.2", "winter_aid.3"])
        self.chat.turn("/save")
        self.chat.turn("1")
        self.assert_tuition_event(self.chat.last_export)

    def test_two_listed_dates_offer_choices_without_writing_anything(self):
        self.resume("January 22, 2027, 01/25/2027")
        self.chat.turn("Save that date.")
        self.assertEqual(self.chat.pending, ["winter_aid.2", "winter_aid.3"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_missing_year_unlisted_date_and_other_policy_date_are_excluded(self):
        self.resume("January 22, February 1, 2027, January 75, 2027",
                    text="Reference number 2027-01-25.")
        self.assertIn("no exportable date", self.chat.turn("Save that date."))
        self.assertIsNone(self.chat.last_export)

    def test_shared_day_within_policy_cannot_identify_which_event_to_save(self):
        policies = load_data("policies.json")
        winter = next(p for p in policies if p["id"] == "winter_aid")
        winter["text"] = winter["text"].replace("January 25, 2027", "January 22, 2027")
        with patch("llm.policy_chat.load_data", return_value=policies):
            self.chat = PolicyChat(self.folder)
        self.resume("January 22, 2027")
        self.assertIn("no exportable date", self.chat.turn("Save that date."))
        self.assertFalse(self.chat.available)

    def test_policy_source_must_agree_with_deadline_summary(self):
        self.source["url"] = "https://example.org/unrelated"
        self.resume("January 22, 2027")
        self.assertFalse(self.chat.available)

    def test_saved_context_takes_precedence_over_the_email_footer(self):
        self.chat.resume_email({"policy": self.source, "reply": "Deadlines: January 22, 2027",
                                "chat_context": {"history": [], "available": ["winter_aid.3"],
                                                 "latest": ["winter_aid.3"], "pending": []}})
        self.assertEqual(self.chat.available, ["winter_aid.3"])

    @skipUnless(os.getenv("HHD_LIVE") == "1", "requires the local Ollama model")
    def test_live_followup_from_a_saved_paraphrased_email(self):
        case = "HHD-AABBCCDDEEFF1234"
        sender = "student@example.org"
        previous = {"case_id": case, "email_id": sender, "decision": "answered",
                    "office": "financial_aid", "policy": self.source,
                    "reply": "Please pay by the date below.\nDeadlines: January 22, 2027"}
        policies = load_data("policies.json")
        with patch.object(utils, "DATA_FOLDER", self.folder):
            utils.save_data("policies.json", policies)
            utils.save_data("history.json", [previous])
            email = {"time": "12:00", "email_id": sender, "subject": f"Re: [{case}] Winter tuition"}
            fee = deliver({**email, "body": "What about the late fee?"}, self.folder)
            self.assertIn("January 25", fee["reply"])
            saved = deliver({**email, "body": "Save the tuition deadline, please."}, self.folder)
            self.assertEqual(saved["case_id"], case)
            self.assert_tuition_event(self.folder / case / saved["attachment"])

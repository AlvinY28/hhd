from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from icalendar import Calendar
import main
from llm import utils


class MailToCalendar(TestCase):
    def test_resume_same_case_across_deliveries(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "policies.json").write_text(json.dumps(utils.load_data("policies.json")))
            with patch.object(utils, "DATA_FOLDER", root):
                def send(subject, body, sender="maya@example.org"):
                    return main.deliver(dict(time="12:00", email_id=sender, subject=subject, body=body), root / "exports")
                question = send("Quick question", "When do I need to pay it?")
                subject = "Re: " + question["reply_subject"]
                tuition = send(subject, "My tuition for winter 2027.")
                self.assertIn("January 22", tuition["reply"])
                self.assertNotIn("case_id", send(subject, "What about the late fee?", "other@example.org"))
                fee = send(subject, "What about the late fee?")
                self.assertIn("January 25", fee["reply"])
                export = send(subject, "Save the tuition deadline, please.")
                self.assertEqual({r["case_id"] for r in (question, tuition, fee, export)}, {question["case_id"]})
                path = root / "exports" / question["case_id"] / export["attachment"]
                ev, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
                self.assertEqual(str(ev["summary"]), "Pay winter tuition")
                self.assertEqual(ev.decoded("dtstart").isoformat(), "2027-01-22")
                self.assertEqual(ev.decoded("dtend").isoformat(), "2027-01-23")
                self.assertEqual(len(utils.load_data("history.json")), 5)

    def test_cost_question_followed_by_named_tuition_export(self):
        messages = [
            "How much will it cost?",
            "My tuition for winter 2027.",
            "What about the late fee?",
            "Save the tuition deadline, please.",
        ]
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "policies.json").write_text(json.dumps(utils.load_data("policies.json")))
            subject = "Student inquiry"
            with patch.object(utils, "DATA_FOLDER", root):
                for index, body in enumerate(messages):
                    result = main.deliver(
                        dict(time="12:00", email_id="student@example.org", subject=subject, body=body),
                        root / "exports", start_thread=True,
                    )
                    if index == 0:
                        self.assertEqual(result["decision"], "clarify")
                        case_id = result["case_id"]
                        subject = "Re: " + result["reply_subject"]
                    self.assertEqual(result["case_id"], case_id)
            path = root / "exports" / case_id / result["attachment"]
            event, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
            self.assertEqual(event.decoded("dtstart").isoformat(), "2027-01-22")
            self.assertEqual(str(event["summary"]), "Pay winter tuition")
            self.assertEqual(event.decoded("dtend").isoformat(), "2027-01-23")

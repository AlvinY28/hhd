"""Exercise the demo and its staff handoff using the real email processor."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import shutil

from icalendar import Calendar

import demo
import main
from llm import utils


class EmailDemoTests(TestCase):
    def test_walkthrough_starts_fresh_and_returns_the_verified_attachment(self):
        deliver = main.deliver
        deliveries = []

        def observe(email, *args, **kwargs):
            result = deliver(email, *args, **kwargs)
            deliveries.append((dict(email), result, len(utils.load_data("history.json"))))
            return result

        with TemporaryDirectory() as tmp, patch.object(main, "deliver", side_effect=observe):
            previous_case = None
            for language in ("en", "zh"):
                log = StringIO()
                with redirect_stdout(log):
                    path = demo.walkthrough(Path(tmp), language)
                self.assertEqual([count for _, _, count in deliveries], [1, 2, 3, 4])
                messages = [email for email, _, _ in deliveries]
                first, tuition, late, saved = [record for _, record, _ in deliveries]
                case = first["case_id"]
                self.assertNotEqual(case, previous_case)
                self.assertEqual(first["decision"], "clarify")
                self.assertIn(first["reply"], log.getvalue())
                for email in messages[1:]:
                    self.assertEqual(email["email_id"], messages[0]["email_id"])
                    self.assertEqual(email["subject"], "Re: " + first["reply_subject"])
                self.assertEqual([record["case_id"] for record in (tuition, late, saved)], [case] * 3)
                self.assertIn("January 22", tuition["reply"])
                self.assertIn("January 25", late["reply"])
                self.assertEqual(path, Path(tmp) / case / saved["attachment"])
                event, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
                self.assertEqual(str(event["SUMMARY"]), "Pay winter tuition")
                self.assertEqual(event.decoded("DTSTART").isoformat(), "2027-01-22")
                previous_case = case
                deliveries.clear()

    def test_unclear_supplement_goes_to_staff(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(utils.DATA_FOLDER / "policies.json", root)
            with patch.object(utils, "DATA_FOLDER", root):
                email = dict(time="09:00", email_id="student@example.org",
                             subject="Help", body="How much will it cost?")
                first = main.deliver(email)
                self.assertEqual(first["decision"], "clarify")
                reply = dict(email, subject="Re: " + first["reply_subject"],
                             body="Sorry, I still don't know which one.")
                result = main.deliver(reply)
                self.assertEqual(result["case_id"], first["case_id"])
                self.assertEqual(result["decision"], "human")

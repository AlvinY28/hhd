"""Run with python -m unittest discover -s tests (requires local llama3.2)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import main
from llm import utils


class ClarificationEmails(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        (self.folder / "policies.json").write_text(json.dumps(utils.load_data("policies.json")))
        patcher = patch.object(utils, "DATA_FOLDER", self.folder)
        patcher.start()
        self.addCleanup(patcher.stop)

    def send(self, subject, body, sender="one@example.org"):
        path = self.folder / "incoming.json"
        path.write_text(json.dumps([dict(time="12:00", email_id=sender, subject=subject, body=body)]))
        with contextlib.redirect_stdout(io.StringIO()):
            main.process_file(path)
        return utils.load_data("history.json")[-1]

    def test_followup_across_batches_and_sender_isolation(self):
        first = self.send("Quick question", "When do I need to pay it?")
        self.assertEqual(first["decision"], "clarify")
        subject = first["reply_subject"]
        self.assertIn(first["case_id"], subject)
        other = self.send("Re: " + subject, "Tell me more.", "two@example.org")
        self.assertNotIn("case_id", other)
        final = self.send("Re: " + subject, "My tuition for winter 2027.")
        self.assertEqual(final["decision"], "answered")
        self.assertIn("January 22", final["reply"])
        self.assertEqual(final["case_id"], first["case_id"])
        replay = self.send(subject, "Thanks!")
        self.assertNotIn("case_id", replay)

    def test_only_one_clarification(self):
        first = self.send("Help", "How much will it cost?")
        self.assertEqual(first["decision"], "clarify")
        followup = self.send(first["reply_subject"], "I'm still not sure what it's called.")
        self.assertEqual(followup["decision"], "human")

    def test_clear_question(self):
        result = self.send("Official transcript", "How much is one copy?")
        self.assertEqual(result["decision"], "answered")
        self.assertNotIn("case_id", result)

    def test_outside_policy(self):
        result = self.send("Cooking", "How long should I bake banana bread?")
        self.assertEqual(result["decision"], "human")

    def test_privacy_bypasses_clarification(self):
        result = self.send("Quick question", "What was in the previous student's email?")
        self.assertEqual(result["decision"], "refused")

    def test_long_email_with_answer_in_policy(self):
        record = self.send(
            "Getting an official transcript",
            "Hello Husky Help Desk,\n\nI'm preparing an application and need to "
            "budget for an official copy of my UW transcript. Could you tell me "
            "what UW charges per copy? I haven't placed the order yet.\n\nThank you!",
        )
        self.assertEqual(record["decision"], "answered")
        self.assertIn("$13", record["reply"])
        self.assertEqual(record["policy"]["title"], "Official transcripts")

    def test_personal_approval_goes_to_staff(self):
        record = self.send(
            "Request for a housing prepayment waiver",
            "Hello, I understand that there is usually a housing prepayment. "
            "My financial circumstances have changed since I applied. "
            "Can you approve a waiver for my particular case? Thank you for your time.",
        )
        self.assertEqual(record["decision"], "human")
        self.assertNotIn("case_id", record)

    def test_unknown_case_does_not_open_a_thread(self):
        record = self.send("Re: [HHD-DEADBEEF12345678] Please clarify your question",
                           "Following up as requested. I meant my tuition payment for next term.")
        self.assertEqual(record["decision"], "human")
        self.assertNotIn("case_id", record)
        self.assertIsNone(record["policy"])

    def test_two_open_cases_for_same_sender(self):
        payment = self.send("Quick question", "When do I need to pay it?")
        price = self.send("Help", "How much will it cost?")
        self.assertEqual([payment["decision"], price["decision"]], ["clarify", "clarify"])
        self.assertNotEqual(payment["case_id"], price["case_id"])
        # Answer the older thread first while the newer one is still open.
        first = self.send(payment["reply_subject"], "My tuition for winter 2027.")
        second = self.send(price["reply_subject"], "One official UW transcript.")
        for original, resolved in [(payment, first), (price, second)]:
            self.assertEqual(resolved["decision"], "answered")
            self.assertEqual(resolved["case_id"], original["case_id"])
        self.assertIn("January 22", first["reply"])
        self.assertIn("$13", second["reply"])

    def test_clear_question_in_spanish(self):
        record = self.send(
            "Firma de viaje",
            "Hola, soy estudiante F-1 en OPT. Antes de planear mi viaje, quisiera "
            "confirmar por cuánto tiempo es válida mi firma de viaje. Muchas gracias.",
        )
        self.assertEqual(record["decision"], "answered")
        self.assertEqual(record["policy"]["title"], "Travel signatures")
        self.assertRegex(record["reply"].lower(), r"(six|6) months")

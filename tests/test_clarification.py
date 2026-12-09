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

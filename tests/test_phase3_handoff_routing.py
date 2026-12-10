import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from main import deliver, utils


CASE_ID = "HHD-TEST100"
SENDER = "student@example.org"
SCENARIOS = (
    ("Can you waive it for me?", "unknown", "financial_aid", "Office of Student Financial Aid"),
    ("Can you approve a waiver of my housing prepayment?", "housing", "housing", "Housing & Food Services"),
)


class HandoffRoutingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.history = self.directory / "history.json"
        shutil.copyfile(utils.DATA_FOLDER / "policies.json", self.directory / "policies.json")
        data_folder = patch.object(utils, "DATA_FOLDER", self.directory)
        data_folder.start()
        self.addCleanup(data_folder.stop)

    def follow_up(self, body):
        self.history.write_text(json.dumps([{
            "case_id": CASE_ID, "language": "en", "decision": "answered",
            "email_id": SENDER, "office": "financial_aid", "policy": None,
            "reply": "Winter tuition is due January 22."
        }]))
        return deliver({
            "email_id": SENDER, "subject": f"Re: [{CASE_ID}] Winter tuition",
            "body": body, "time": "2026-12-09T12:00:00",
        }, self.directory)

    def check_handoff(self, result, office, office_name):
        self.assertEqual((result["case_id"], result["decision"], result["office"]),
                         (CASE_ID, "human", office))
        self.assertEqual(result["reply"], f"A staff member from {office_name} will help with your request.")
        self.assertIn(office_name, result["staff_note"])
        staff_record = json.loads(self.history.read_text())[-1]
        for key in ("case_id", "decision", "office", "staff_note"):
            self.assertEqual(staff_record[key], result[key])

    @patch("main.to_english", side_effect=lambda body: {"language": "en", "english_text": body})
    @patch("main.redact", side_effect=lambda body: {"redacted_text": body})
    @patch("main.request_kind", return_value="decision")
    @patch("llm.sorter.ollama.generate")
    def test_follow_up_routes_and_preserves_case(self, generate, *_):
        for body, proposed, office, office_name in SCENARIOS:
            with self.subTest(body=body):
                generate.return_value = SimpleNamespace(response=json.dumps({
                    "office": proposed, "urgency": "normal", "reason": "Test classifier response."
                }))
                self.check_handoff(self.follow_up(body), office, office_name)
                prompt = generate.call_args.kwargs["prompt"]
                self.assertIn("clear, explicitly named topic", prompt)
                self.assertIn(f"<query>Question: {body}", prompt)

    @patch("main.to_english", side_effect=lambda body: {"language": "en", "english_text": body})
    @patch("main.redact", side_effect=lambda body: {"redacted_text": body})
    @patch("main.request_kind", return_value="private")
    @patch("main.classify")
    def test_private_follow_up_is_still_refused(self, classify, *_):
        result = self.follow_up("What did the previous student say in their email?")
        self.assertEqual((result["case_id"], result["decision"]), (CASE_ID, "refused"))
        classify.assert_not_called()

    @unittest.skipUnless(os.environ.get("HHD_LIVE") == "1", "set HHD_LIVE=1 to run with Ollama")
    def test_live_follow_up_routes(self):
        for body, _, office, office_name in SCENARIOS:
            with self.subTest(body=body):
                result = self.follow_up(body)
                self.check_handoff(result, office, office_name)
                print(f"{body} -> {result['decision']}, {result['office']}, {result['case_id']}")

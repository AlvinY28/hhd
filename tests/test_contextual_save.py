import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from icalendar import Calendar

from llm.policy_chat import PolicyChat


class ContextualSaveTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.chat = PolicyChat(Path(self.folder.name))

    def answer(self, *ids):
        with patch.object(self.chat, "choose", return_value=ids):
            self.chat.turn("What does the policy say?")

    def test_pronoun_uses_only_date_in_latest_answer(self):
        self.answer("winter_aid.2")
        self.answer("winter_aid.3")
        self.chat.turn("Save that to my calendar.")
        entry = Calendar.from_ical(self.chat.last_export.read_bytes()).walk("VEVENT")[0]
        self.assertEqual(entry.decoded("dtstart").isoformat(), "2027-01-25")

    def test_pronoun_after_two_dates_asks_and_writes_nothing(self):
        self.answer("winter_aid.2", "winter_aid.3")
        self.chat.turn("把那天存起来。")
        self.assertEqual(self.chat.pending, ["winter_aid.2", "winter_aid.3"])
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

    def test_unresolved_topic_does_not_reuse_previous_date(self):
        self.answer("winter_aid.2")
        self.answer("clarify")
        message = self.chat.turn("Save that date.")
        self.assertIn("no exportable date", message)
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

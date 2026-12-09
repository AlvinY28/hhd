"""Opt-in integration checks using the real local Ollama service."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from icalendar import Calendar

from demo import walkthrough
from llm.policy_chat import PolicyChat


@unittest.skipUnless(os.environ.get("HHD_LIVE") == "1", "set HHD_LIVE=1 to run with Ollama")
class LiveChatTests(unittest.TestCase):
    def test_bilingual_walkthrough(self):
        for language in ("en", "zh"):
            with self.subTest(language=language), TemporaryDirectory() as folder:
                path = walkthrough(Path(folder), language)
                entry = Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]
                self.assertEqual(entry.decoded("dtstart").isoformat(), "2027-01-22")

    def test_choose_late_fee_and_cancel(self):
        with TemporaryDirectory() as folder:
            chat = PolicyChat(Path(folder))
            chat.turn("When is my Winter 2027 tuition due?")
            chat.turn("What about the late fee?")
            chat.turn("/save")
            self.assertEqual(len(chat.pending), 2)
            chat.turn("0")
            self.assertEqual(list(Path(folder).iterdir()), [])
            chat.turn("/save")
            n = chat.pending.index("winter_aid.3") + 1
            chat.turn(str(n))
            entry = Calendar.from_ical(chat.last_export.read_bytes()).walk("VEVENT")[0]
            self.assertEqual(entry.decoded("dtstart").isoformat(), "2027-01-25")

    def test_new_topic_has_no_stale_calendar_choices(self):
        with TemporaryDirectory() as folder:
            chat = PolicyChat(Path(folder))
            chat.turn("When is my Winter 2027 tuition due?")
            self.assertIn("$13", chat.turn("What is the price of an official transcript?"))
            self.assertIn("no exportable date", chat.turn("Save that to my calendar."))
            self.assertFalse(chat.pending)
            self.assertEqual(list(Path(folder).iterdir()), [])

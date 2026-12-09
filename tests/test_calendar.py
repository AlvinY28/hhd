import tempfile
import unittest
from pathlib import Path

from llm.calendar_export import calendar_events, write_event
from llm.utils import load_data


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.policies = {p["id"]: p for p in load_data("policies.json")}

    def test_dates_keep_their_meaning(self):
        events = calendar_events(self.policies["winter_aid"])
        self.assertEqual([(e.title, e.day.isoformat()) for e in events], [
            ("Winter financial aid starts", "2026-12-31"),
            ("Pay winter tuition", "2027-01-22"),
            ("Late tuition fee starts", "2027-01-25"),
        ])

    def test_dates_come_from_the_supplied_policy(self):
        policy = dict(self.policies["winter_aid"])
        policy["text"] = policy["text"].replace("January 22, 2027", "February 3, 2028")
        self.assertEqual(calendar_events(policy)[1].day.isoformat(), "2028-02-03")

    def test_fees_and_ranges_are_not_deadline_events(self):
        for key in ["transcripts", "winter_cancellation", "netid_password"]:
            self.assertEqual(calendar_events(self.policies[key]), [])

    def test_calendar_roundtrip(self):
        from icalendar import Calendar
        event = calendar_events(self.policies["winter_aid"])[1]
        with tempfile.TemporaryDirectory() as folder:
            path = write_event(event, Path(folder))
            entry = Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]
            self.assertEqual(entry.decoded("dtstart"), event.day)
            self.assertEqual(entry.decoded("dtend").isoformat(), "2027-01-23")
            self.assertEqual(str(entry["summary"]), event.title)
            self.assertEqual(str(entry["url"]), self.policies["winter_aid"]["url"])
            self.assertEqual(write_event(event, Path(folder)), path)
            self.assertEqual(len(list(Path(folder).glob("*.ics"))), 1)

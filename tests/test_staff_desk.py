import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from inbox import Inbox, StaffDesk
from staff_cases import ACKNOWLEDGED, read_cases


class StaffHistoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        self.path = self.state / "history.json"

    def test_thread_timeline_policy_title_stable_legacy_ids_and_privacy(self):
        private = "Private student 9998877"
        case_id = "HHD-123456ABCDEF7890"
        base = {"email_id": "student@example.org", "office": "registrar", "subject": private,
                "body": private, "reply": private, "staff_note": private, "chat_context": private}
        records = [
            dict(base, decision="clarify", case_id=case_id, time="2026-01-08T08:00:00-08:00"),
            dict(base, decision="answered", case_id=case_id, time="2026-01-08T17:00:00Z",
                 policy={"title": "Official transcripts", "url": private}),
            dict(base, decision="answered", subject=f"Re: [{case_id}] {private}",
                 staff_note=ACKNOWLEDGED, time="2026-01-08T09:30:00-08:00"),
            dict(base, decision="human", subject=f"Re: [{case_id}]", email_id="other@example.org",
                 time="2026-01-08T16:30:00Z", policy={"title": private}),
            dict(base, decision=private, office=private, case_id="/tmp/" + private, time=private),
        ]
        self.path.write_text(json.dumps(records))
        cases = read_cases(self.state)
        self.assertEqual(len(cases), 3)
        thread, legacy, invalid = cases
        self.assertEqual((thread["id"], thread["subject"], thread["status"]),
                         (case_id, "Official transcripts", "answered"))
        self.assertEqual([entry["decision"] for entry in thread["entries"]], ["clarify", "answered", "answered"])
        self.assertEqual(thread["entries"][-1]["note"], ACKNOWLEDGED)
        self.assertIn("Official transcripts", thread["entries"][1]["note"])
        self.assertEqual(set(thread), {"id", "subject", "status", "office", "updated_at", "entries"})
        self.assertEqual(set(thread["entries"][0]), {"time", "decision", "office", "note"})
        self.assertEqual((invalid["office"], invalid["status"], invalid["updated_at"]), ("unknown", "unknown", None))
        received = json.dumps(cases)
        for value in [private, "@example.org", "/tmp/", "email_id", "chat_context"]:
            self.assertNotIn(value, received)
        self.path.write_text(json.dumps(records + [dict(base, decision="answered")]))
        self.assertIn(legacy["id"], [case["id"] for case in read_cases(self.state)])

    def test_status_tracks_latest_event_and_cannot_be_linked_by_subject_alone(self):
        tag = "HHD-AAA111"
        base = {"email_id": "a@example.org", "office": "registrar", "case_id": tag}
        rows = [
            dict(base, time="2026-01-08T11:00:00Z", decision="human", office="housing"),
            dict(base, time="2026-01-08T09:00:00Z", decision="answered", policy={"title": "Official transcripts"}),
            {"email_id": "b@example.org", "subject": f"[{tag}]", "decision": "answered",
             "time": "2026-01-08T10:00:00Z", "staff_note": ACKNOWLEDGED},
            {"email_id": "a@example.org", "subject": f"[{tag}]", "decision": "human",
             "time": "2026-01-08T10:15:00Z", "staff_note": "No matching open case for this sender."},
        ]
        self.path.write_text(json.dumps(rows))
        cases = read_cases(self.state)
        self.assertEqual(len(cases), 3)
        self.assertEqual((cases[0]["id"], cases[0]["status"], cases[0]["office"]), (tag, "human", "housing"))
        self.assertIn("Housing & Food Services", cases[0]["subject"])
        self.assertEqual([e["decision"] for e in cases[0]["entries"]], ["answered", "human"])

    def test_listeners_are_separate_and_read_only(self):
        def start(handler, token):
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            server.authority = f"127.0.0.1:{server.server_port}"
            server.token, server.state_dir = token, self.state
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            return "http://" + server.authority

        staff, student = start(StaffDesk, "staff-session"), start(Inbox, "student-session")
        for base, current_token, other_token in [
            (staff, "staff-session", "student-session"), (student, "student-session", "staff-session")
        ]:
            with urlopen(base, timeout=2) as response:
                page = response.read().decode()
            self.assertIn(current_token, page)
            self.assertNotIn(other_token, page)
            self.assertNotIn("__SESSION__", page)
        for asset, content_type in [("/staff.js", "text/javascript"), ("/staff.css", "text/css")]:
            with urlopen(staff + asset, timeout=2) as response:
                self.assertEqual(response.headers.get_content_type(), content_type)
                self.assertTrue(response.read())
        api = "/api/staff/cases"
        for root, route, token, method, code in [
            (staff, api, "", "GET", 403), (staff, api, "student-session", "GET", 403),
            (student, api, "student-session", "GET", 404),
            (student, "/staff.js", "student-session", "GET", 404),
            (staff, "/inbox.js", "staff-session", "GET", 404),
            (staff, "/message", "staff-session", "POST", 405),
            (staff, "/download/test", "staff-session", "GET", 404),
            (staff, api, "staff-session", "POST", 405),
        ]:
            with self.subTest(route=route, root=root, token=token, method=method):
                with self.assertRaises(HTTPError) as blocked:
                    urlopen(Request(root + route, headers={"X-Inbox-Session": token}, method=method), timeout=2)
                self.assertEqual(blocked.exception.code, code)
        req = Request(staff + api, headers={"X-Inbox-Session": "staff-session"})
        with urlopen(req, timeout=2) as response:
            self.assertEqual(json.load(response), {"cases": []})
        self.assertEqual(list(self.state.iterdir()), [])
        self.path.write_text(json.dumps([{"decision": "refused", "office": "unknown"}]))
        before = self.path.read_bytes()
        with urlopen(req, timeout=2) as response:
            self.assertEqual(json.load(response)["cases"][0]["status"], "refused")
        self.assertEqual(self.path.read_bytes(), before)
        with self.assertRaises(HTTPError) as blocked:
            urlopen(Request(staff + api, headers={"Host": "unrelated.test", "X-Inbox-Session": "staff-session"}),
                    timeout=2)
        self.assertEqual(blocked.exception.code, 403)

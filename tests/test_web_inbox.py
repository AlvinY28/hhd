"""The browser can retrieve a slow reply without sending the email a second time."""
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import json
from threading import Event, Lock, Thread
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen

import inbox


class BrowserDeliveryTests(unittest.TestCase):
    def test_waiting_for_one_email_and_reading_its_result(self):
        ready, release = Event(), Event()
        def process(server, subject, body):
            ready.set()
            if not release.wait(5):
                raise RuntimeError("timed out waiting for the simulated reply")
            return {"decision": "answered", "reply": "Recorded test reply"}

        server = ThreadingHTTPServer(("127.0.0.1", 0), inbox.Inbox)
        server.authority = "127.0.0.1:" + str(server.server_port)
        server.token = "local-test"
        server.jobs_lock, server.jobs = Lock(), {}
        root = "http://" + server.authority
        headers = {"X-Inbox-Session": server.token, "Prefer": "respond-async"}
        with ThreadPoolExecutor(max_workers=1) as executor, patch.object(inbox, "process_message", side_effect=process) as worker:
            server.workers = executor
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                req = Request(root + "/message", headers=headers,
                              data=json.dumps({"subject": "Question", "body": "Test email"}).encode())
                with urlopen(req, timeout=5) as response:
                    self.assertEqual(response.status, 202)
                    poll = Request(root + json.load(response)["result_url"], headers=headers)
                self.assertTrue(ready.wait(3))
                with urlopen(poll, timeout=5) as response:
                    self.assertEqual(response.status, 202)
                release.set()
                job = next(iter(server.jobs.values()))[1]
                job.result(timeout=5)
                for _ in range(2):
                    with urlopen(poll, timeout=5) as response:
                        self.assertEqual(json.load(response)["reply"], "Recorded test reply")
                self.assertEqual(worker.call_count, 1)
            finally:
                release.set()
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

"""Single-user local inbox. Incoming messages take the same path as a JSON email batch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import shutil
import webbrowser

from icalendar import Calendar

from llm import utils
from main import deliver
from staff_cases import read_cases


ROOT = Path(__file__).resolve().parent


class LocalDesk(BaseHTTPRequestHandler):
    def send_bytes(self, data, content_type, status=200, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def json_reply(self, value, status=200):
        self.send_bytes(json.dumps(value).encode(), "application/json", status)

    def local_request(self):
        return self.headers.get("Host") == self.server.authority

    def serve_asset(self, name):
        path = ROOT / "web" / name
        if name.endswith(".html"):
            page = path.read_text(encoding="utf-8").replace("__SESSION__", self.server.token)
            return self.send_bytes(page.encode(), "text/html; charset=utf-8")
        mime = "text/css" if name.endswith(".css") else "text/javascript"
        return self.send_bytes(path.read_bytes(), mime + "; charset=utf-8")


class StaffDesk(LocalDesk):
    def do_GET(self):
        if not self.local_request():
            return self.send_error(403)
        if self.path == "/":
            return self.serve_asset("staff.html")
        if self.path in ("/staff.css", "/staff.js"):
            return self.serve_asset(self.path[1:])
        if self.path != "/api/staff/cases":
            return self.send_error(404)
        if self.headers.get("X-Inbox-Session") != self.server.token:
            return self.send_error(403)
        try:
            cases = read_cases(self.server.state_dir)
        except (OSError, ValueError) as exc:
            self.log_error("Cannot read local case history: %s", type(exc).__name__)
            return self.json_reply({"error": "Case history is temporarily unavailable."}, 503)
        return self.json_reply({"cases": cases})

    def do_POST(self):
        return self.send_error(405)


class Inbox(LocalDesk):
    def do_GET(self):
        if not self.local_request():
            return self.send_error(403)
        if self.path == "/":
            return self.serve_asset("inbox.html")
        if self.path in ("/inbox.css", "/inbox.js"):
            return self.serve_asset(self.path[1:])
        action, _, key = self.path[1:].partition("/")
        if action == "result":
            if self.headers.get("X-Inbox-Session") != self.server.token:
                return self.send_error(403)
            with self.server.jobs_lock:
                job = self.server.jobs.get(key)
            if job is None:
                return self.json_reply({"error": "This reply has expired. Start a new email."}, 404)
            work = job[1]
            if not work.done():
                return self.json_reply({"pending": True}, 202)
            try:
                return self.json_reply(work.result())
            except Exception as exc:
                self.log_error("Local processing failed: %s", type(exc).__name__)
                return self.json_reply({"error": "The help desk could not finish. Check Ollama and try again."}, 503)
        if action not in ("calendar", "download"):
            return self.send_error(404)
        path = self.server.attachments.get(key)
        if not path or not path.is_file():
            return self.send_error(404)
        raw = path.read_bytes()
        if action == "download":
            return self.send_bytes(raw, "text/calendar", headers={
                "Content-Disposition": f'attachment; filename="{path.name}"'})
        event, = Calendar.from_ical(raw).walk("VEVENT")
        return self.json_reply({"title": str(event["summary"]), "date": event.decoded("dtstart").isoformat(),
                                "description": str(event["description"]), "source": str(event["url"]),
                                "filename": path.name})

    def do_POST(self):
        if self.path != "/message" or not self.local_request() or self.headers.get("X-Inbox-Session") != self.server.token:
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16000:
                return self.json_reply({"error": "Please send a shorter message."}, 400)
            msg = json.loads(self.rfile.read(size))
            subject, body = msg["subject"].strip(), msg["body"].strip()
            if not (subject and body):
                raise ValueError("Missing subject or message")
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.json_reply({"error": "Enter a subject and a message."}, 400)
        if self.headers.get("Prefer") == "respond-async":
            server = self.server
            with server.jobs_lock:
                now = monotonic()
                expired = [key for key, (started, work) in server.jobs.items()
                           if work.done() and now - started > 600]
                for key in expired:
                    del server.jobs[key]
                if len(server.jobs) >= 128:
                    return self.json_reply({"error": "The inbox is busy. Try again in a moment."}, 429)
                key = secrets.token_urlsafe(24)
                server.jobs[key] = (now, server.workers.submit(process_message, server, subject, body))
            return self.json_reply({"result_url": "/result/" + key}, 202)
        try:
            self.json_reply(process_message(self.server, subject, body))
        except Exception as exc:
            self.log_error("Local processing failed: %s", type(exc).__name__)
            self.json_reply({"error": "The local help desk could not finish. Check Ollama and try again."}, 503)


def process_message(server, subject, body):
    result = deliver(dict(subject=subject, body=body, time=datetime.now().astimezone().isoformat(),
                          email_id=server.sender), server.exports, start_thread=True)
    public = {k: result[k] for k in ("decision", "reply", "policy", "case_id", "reply_subject") if k in result}
    if result.get("attachment"):
        key = secrets.token_urlsafe(24)
        server.attachments[key] = server.exports / result["case_id"] / result["attachment"]
        public["calendar"] = key
    return public


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int)
    p.add_argument("--staff", action="store_true", help="Open the separate read-only staff desk")
    p.add_argument("--sender", default="student@example.org")
    p.add_argument("--state-dir", type=Path)
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()
    if args.state_dir and not args.staff:
        args.state_dir.mkdir(exist_ok=True, parents=True)
        policy = args.state_dir / "policies.json"
        if not policy.exists():
            shutil.copyfile(utils.DATA_FOLDER / "policies.json", policy)
        utils.DATA_FOLDER = args.state_dir
    port = args.port if args.port is not None else (8766 if args.staff else 8765)
    server = ThreadingHTTPServer(("127.0.0.1", port), StaffDesk if args.staff else Inbox)
    server.authority = f"127.0.0.1:{server.server_port}"
    server.token = secrets.token_urlsafe(24)
    if args.staff:
        server.state_dir = args.state_dir or utils.DATA_FOLDER
    else:
        server.sender = args.sender
        server.exports = (args.state_dir or ROOT) / "exports"
        server.attachments = {}
        server.workers = ThreadPoolExecutor(max_workers=1)
        server.jobs_lock = Lock()
        server.jobs = {}
    url = "http://" + server.authority
    print(url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if not args.staff:
            server.workers.shutdown(wait=True, cancel_futures=True)


if __name__ == "__main__":
    main()

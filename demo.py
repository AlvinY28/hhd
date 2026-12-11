"""Run a four-email student thread and verify its exported calendar event."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from icalendar import Calendar

import main
from llm import utils
from llm.calendar_export import calendar_events


SCRIPTS = {
    "en": ["When do I need to pay it?", "My tuition for winter 2027.",
           "What about the late fee?", "Save the tuition deadline, please."],
    "zh": ["我什么时候要交这笔钱？", "我是说 2027 年冬季学期的学费。",
           "那滞纳金从哪天开始算？", "把交学费的那天存进日历。"],
}


def walkthrough(folder, language):
    """Send four emails in a clean local inbox and keep the attachment in folder."""
    subject = "Quick question" if language == "en" else "想问一下"
    original_folder = utils.DATA_FOLDER
    with TemporaryDirectory() as temporary:
        inbox = Path(temporary)
        shutil.copyfile(original_folder / "policies.json", inbox / "policies.json")
        utils.DATA_FOLDER = inbox
        try:
            records = []
            for turn, question in enumerate(SCRIPTS[language]):
                print(f"\nStudent > {question}\nSubject: {subject}", flush=True)
                result = main.deliver({"time": f"09:0{turn}", "email_id": "student@example.org",
                                       "subject": subject, "body": question}, folder)
                print(result["reply"], flush=True)
                if turn == 0:
                    if result["decision"] != "clarify" or not result.get("reply_subject"):
                        raise RuntimeError("The first email did not open a clarification case.")
                    subject = "Re: " + result["reply_subject"]
                records.append(result)
        finally:
            utils.DATA_FOLDER = original_folder

    first, tuition, late_fee, saved = records
    case = first["case_id"]
    if any(r.get("case_id") != case or r["decision"] != "answered" for r in records[1:]):
        raise RuntimeError("The replies did not resolve in the original email thread.")
    policy = next(p for p in utils.load_data("policies.json") if p["id"] == "winter_aid")
    events = {e.title: e for e in calendar_events(policy)}
    deadline = events["Pay winter tuition"]
    if deadline.evidence not in tuition["reply"] or events["Late tuition fee starts"].evidence not in late_fee["reply"]:
        raise RuntimeError("The tuition and late-fee replies did not match their policy dates.")
    if not saved.get("attachment"):
        raise RuntimeError("The final email did not produce an attachment.")
    path = Path(folder) / case / saved["attachment"]
    entry, = Calendar.from_ical(path.read_bytes()).walk("VEVENT")
    if str(entry["SUMMARY"]) != deadline.title or entry.decoded("DTSTART") != deadline.day:
        raise RuntimeError("The exported event does not match the requested tuition deadline.")
    print(f"\nCalendar preview | {deadline.day} | {deadline.title} | All day", flush=True)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=SCRIPTS, default="en")
    parser.add_argument("--export-dir", type=Path, default=Path(__file__).resolve().parent / "exports")
    args = parser.parse_args()
    walkthrough(args.export_dir, args.language)

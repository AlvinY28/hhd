"""Play a real three-turn conversation and verify its exported calendar event."""
import argparse
from pathlib import Path

from icalendar import Calendar

from llm.policy_chat import PolicyChat


SCRIPTS = {
    "en": [
        "When is my Winter 2027 tuition due?",
        "What about the late fee?",
        "Save the tuition deadline, please.",
    ],
    "zh": ["冬季学费哪天交？", "那滞纳金从哪天开始算？", "把交学费的那天存进日历。"],
}


def walkthrough(folder, language):
    chat = PolicyChat(folder)
    expected = chat.events["winter_aid.2"]
    late_fee = chat.events["winter_aid.3"]
    replies = []
    for question in SCRIPTS[language]:
        print(f"\nStudent > {question}", flush=True)
        reply = chat.turn(question)
        print(reply, flush=True)
        replies.append(reply)
    if expected.evidence not in replies[0] or late_fee.evidence not in replies[1]:
        raise RuntimeError("The answers did not match both source sentences. Check the transcript above.")
    path = chat.last_export
    if path is None:
        raise RuntimeError("No new event was exported in this session.")
    entry = Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]
    if str(entry["SUMMARY"]) != expected.title or entry.decoded("DTSTART") != expected.day:
        raise RuntimeError("The exported event does not match the selected policy date.")
    print(f"\nCalendar preview | {entry.decoded('DTSTART')} | {entry['SUMMARY']} | All day")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=SCRIPTS, default="en")
    parser.add_argument("--export-dir", type=Path, default=Path(__file__).resolve().parent / "exports")
    args = parser.parse_args()
    walkthrough(args.export_dir, args.language)

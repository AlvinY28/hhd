"""Build read-only staff case summaries from the inbox's append-only delivery history."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from main import CASE_TAG, OFFICE_NAMES


CATALOG = Path(__file__).resolve().parent / "data" / "policies.json"
CASE_ID = re.compile(r"HHD-[A-Z0-9]{1,48}", re.ASCII)
ACKNOWLEDGED = "The sender acknowledged the reply."
DEFAULT_NOTES = {
    "answered": "The help desk answered this message.",
    "clarify": "The help desk requested more information from the student.",
    "human": "Staff review is needed.",
    "refused": "The help desk declined to share private information.",
    "unknown": "No recognized decision was recorded.",
}
SUBJECTS = {
    "answered": "Answered inquiry",
    "clarify": "Clarification requested",
    "human": "Request for staff review",
    "refused": "Privacy request",
    "unknown": "Recorded inquiry",
}
# Only these recognizable application-generated notes can pass through verbatim.
STANDARD_NOTES = frozenset({
    ACKNOWLEDGED,
    "The student still cannot identify the topic. Staff should follow up.",
    "The student replied but the request is still unclear. Please follow up.",
    "Waiting for the sender to clarify the request.",
    "Answered from policy after removing unsupported claims. Review the omitted sentences.",
    "Follow-up answered in the same case.",
    "Review the student's follow-up.",
    "Attached the requested calendar event.",
    "No matching open case for this sender.",
})


def safe_note(row, decision, office, title):
    note = row.get("staff_note")
    name = OFFICE_NAMES[office]
    if isinstance(note, str) and note in STANDARD_NOTES:
        return note
    if decision == "human":
        if note in (f"The sender requests an individual decision. Staff at {name} should review the case and reply.",
                    f"Staff at {name} should review the student's individual request."):
            return f"An individual decision requires review by {name}."
        if note == f"No policy resolves this request. Staff at {name} should review the email and reply.":
            return f"No public policy resolved the question. {name} should review it."
    if decision == "answered" and title:
        return f"Answered using the public policy “{title}”."
    return DEFAULT_NOTES[decision]


def utc_time(value):
    if not isinstance(value, str):
        return None
    try:
        # Historical batches use local wall-clock times. New inbox messages include an offset.
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")
    except (ValueError, OverflowError, OSError):
        return None


def read_cases(state_dir):
    # Inbox writers replace history.json atomically. A read sees one completed snapshot.
    try:
        history = json.loads((state_dir / "history.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(history, list):
        raise ValueError("Invalid history")
    public_titles = {p["title"] for p in json.loads(CATALOG.read_text(encoding="utf-8"))}
    groups, owners = {}, {}
    for index, row in enumerate(history, 1):
        if not isinstance(row, dict):
            continue
        sender = row.get("email_id")
        sender = sender.strip().casefold() if isinstance(sender, str) else ""
        key = row.get("case_id")
        key = key.upper() if isinstance(key, str) else ""
        if CASE_ID.fullmatch(key):
            owners.setdefault(key, sender)
        else:
            # Earlier inbox versions omitted the ID on acknowledgments. Only join
            # an existing case when the stored reply confirms a matching sender.
            subject = row.get("subject")
            tag = CASE_TAG.search(subject) if isinstance(subject, str) else None
            referenced = tag.group(1).upper() if tag else ""
            if (row.get("staff_note") == ACKNOWLEDGED and sender and
                    owners.get(referenced) == sender):
                key = referenced
            else:
                key = f"LOCAL-{index:06d}"

        decision = row.get("decision")
        decision = decision if isinstance(decision, str) and decision in DEFAULT_NOTES else "unknown"
        office = row.get("office")
        office = office if isinstance(office, str) and office in OFFICE_NAMES else "unknown"
        policy = row.get("policy")
        title = policy.get("title") if isinstance(policy, dict) else None
        title = title if isinstance(title, str) and title in public_titles else None
        entry = {"time": utc_time(row.get("time")), "decision": decision, "office": office,
                 "note": safe_note(row, decision, office, title)}
        groups.setdefault(key, []).append((entry, title, index))

    cases = []
    for key, events in groups.items():
        events.sort(key=lambda event: (event[0]["time"] or "", event[2]))
        latest, _, last_index = events[-1]
        subject = next((title for event, title, _ in reversed(events)
                        if title and event["office"] == latest["office"]), None)
        if subject is None:
            subject = f"{SUBJECTS[latest['decision']]} · {OFFICE_NAMES[latest['office']]}"
        case = {"id": key, "subject": subject, "status": latest["decision"],
                "office": latest["office"], "updated_at": latest["time"],
                "entries": [entry for entry, _, _ in events]}
        cases.append((case, last_index))
    cases.sort(key=lambda pair: (pair[0]["updated_at"] or "", pair[1]), reverse=True)
    return [case for case, _ in cases]

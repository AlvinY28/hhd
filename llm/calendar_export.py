"""Calendar events made exclusively from the project's public policy records."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import NAMESPACE_URL, uuid5

from icalendar import Calendar, Event

from .utils import split_sentences


# These labels describe the event, not its date. An event disappears if its
# source no longer contains the reviewed wording and a single explicit date.
LABELS = {
    "winter_aid": [
        ("financial aid starts to pay", "Winter financial aid starts"),
        ("tuition due date", "Pay winter tuition"),
        ("late payment fee is added", "Late tuition fee starts"),
    ],
    "fafsa": [("priority filing date", "Priority FAFSA / WASFA filing")],
    "winter_drops": [("last day to change", "Change registration without a fee")],
}
FULL_DATE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) "
    r"\d{1,2}, \d{4}\b"
)


# The Details footer joins values with commas, including the comma inside an
# English date. Match only complete list items that include an explicit year.
DEADLINE_ITEM = re.compile(
    r"(?:^|,)\s*([A-Za-z]+\.? \d{1,2}, \d{4}|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"
    r"(?=\s*(?:,|$))"
)


def email_deadline_days(reply):
    """Read complete dates from the Details lines of a previous policy reply."""
    days = set()
    for line in reply.splitlines():
        if not line.startswith("Deadlines:"):
            continue
        for item in DEADLINE_ITEM.findall(line.removeprefix("Deadlines:")):
            value = item.replace("Sept.", "Sep").replace(".", "")
            for fmt in ("%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%Y-%m-%d"):
                try:
                    days.add(datetime.strptime(value, fmt).date())
                    break
                except ValueError:
                    continue
    return days


@dataclass(frozen=True)
class PolicyEvent:
    title: str
    day: date
    evidence: str
    url: str


def calendar_events(policy):
    events = []
    for sentence in split_sentences(policy["text"]):
        dates = FULL_DATE.findall(sentence)
        if len(dates) != 1:
            continue
        for phrase, title in LABELS.get(policy["id"], []):
            if phrase in sentence.lower():
                day = datetime.strptime(dates[0], "%B %d, %Y").date()
                events.append(PolicyEvent(title, day, sentence, policy["url"]))
    return events


def write_event(item, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    event = Event()
    event.add("uid", str(uuid5(NAMESPACE_URL, f"{item.url}#{item.title}-{item.day}")) + "@hhd.local")
    event.add("dtstamp", datetime.now(timezone.utc))
    event.add("dtstart", item.day)
    event.add("dtend", item.day + timedelta(days=1))
    event.add("summary", item.title)
    event.add("description", item.evidence)
    event.add("url", item.url)
    calendar = Calendar()
    calendar.add("prodid", "-//Husky Help Desk//Policy dates//EN")
    calendar.add("version", "2.0")
    calendar.add_component(event)
    slug = re.sub(r"[^a-z0-9]+", "-", item.title.lower()).strip("-")
    path = folder / f"{slug}-{item.day}.ics"
    temp_path = None
    try:
        with NamedTemporaryFile(dir=folder, delete=False) as tmp:
            temp_path = Path(tmp.name)
            tmp.write(calendar.to_ical())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return path

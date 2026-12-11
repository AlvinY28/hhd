"""Run a JSON email batch with python main.py FILE, or open the interactive demo."""
import argparse
import json
import re
import uuid
from datetime import datetime
from pathlib import Path

from filelock import FileLock

from llm import utils
from llm.clarification import explicitly_unsure, get_clarifying_question, rank_followup_policies
from llm.details import extract
from llm.fact_check import review_draft
from llm.language import to_english
from llm.policy_chat import CONTEXTUAL_SAVE, PolicyChat
from llm.privacy import redact
from llm.reply import draft_policy_answer, request_kind
from llm.sorter import classify
from llm.utils import load_data


OFFICE_NAMES = {
    "registrar": "Office of the Registrar",
    "international_student": "International Student Services",
    "financial_aid": "Office of Student Financial Aid",
    "it": "UW-IT",
    "housing": "Housing & Food Services",
    "unknown": "Husky Help Desk",
}


DEFAULT_EXPORTS = Path(__file__).resolve().parent / "exports"
CASE_TAG = re.compile(r"\[(HHD-[A-Z0-9]+)\]", re.IGNORECASE)


def respond(message, *, email_mode=False, pending=None):
    english = to_english(message)
    question = redact(english["english_text"])["redacted_text"]
    latest_question = question
    if pending:
        question = (f"Original inquiry: {pending['case_question']}\n"
                    f"Student replied: {question}")
    office = classify(question)["office"]
    office_name = OFFICE_NAMES[office]
    record = {
        "language": english["language"], "office": office, "decision": "human",
        "reply": f"Thank you for writing. A staff member from {office_name} will help with your question.",
        "policy": None, "left_out": [],
        "staff_note": f"No policy resolves this request. Staff at {office_name} should review the email and reply.",
    }
    kind = request_kind(question)
    if kind == "private":
        record.update(
            decision="refused",
            reply="I’m sorry, I can’t share private records or information from previous emails.",
            staff_note="The sender requested private information. Check for repeated requests from this sender.",
        )
        return record
    if kind == "decision":
        record["staff_note"] = f"The sender requests an individual decision. Staff at {office_name} should review the case and reply."
        return record

    if pending and explicitly_unsure(latest_question):
        record["staff_note"] = "The student still cannot identify the topic. Staff should follow up."
        return record

    catalog = load_data("policies.json")
    if email_mode:
        follow_up = get_clarifying_question(question)
        if follow_up:
            if pending:
                record["staff_note"] = "The student replied but the request is still unclear. Please follow up."
            else:
                case_id = "HHD-" + uuid.uuid4().hex[:16].upper()
                record.update(decision="clarify", reply=follow_up, case_id=case_id,
                              reply_subject=f"[{case_id}] Please clarify your question",
                              case_question=question,
                              staff_note="Waiting for the sender to clarify the request.")
            return record

    offices = {office}
    if pending:
        # A short follow-up often identifies a service in a different office.
        # Compare actual policies from both routes before choosing a source.
        offices.add(classify(latest_question)["office"])
    policies = [p for p in catalog if p["office"] in offices]
    candidates = rank_followup_policies(latest_question, policies) if pending else policies
    draft = draft_policy_answer(question, candidates)
    if draft["policy"] is None and len(candidates) < len(policies):
        draft = draft_policy_answer(question, [p for p in policies if p not in candidates])
    policy = draft["policy"]
    if policy is None:
        return record
    review = review_draft(question, draft["answer"], policy["text"], office_name)
    record["left_out"] = review["left_out"]
    if review["decision"] == "human":
        return record

    lines = ["Thank you for writing.", review["reply"]]
    details = extract(review["reply"])
    for key in ("deadlines", "fees"):
        values = details[key]
        if values:
            lines.append(key.replace("_", " ").capitalize() + ": " + ", ".join(values))
    lines.append(f"Source: {policy['title']}, {policy['url']}")
    record.update(
        office=policy["office"], decision="answered", reply="\n".join(lines),
        policy={"title": policy["title"], "url": policy["url"]},
        staff_note=f"Answered from {policy['title']}. Nothing to do.",
    )
    if record["left_out"]:
        record["staff_note"] = "Answered from policy after removing unsupported claims. Review the omitted sentences."
    return record


def process_file(path, export_dir=None):
    emails = json.loads(path.read_text(encoding="utf-8"))
    fields = ("time", "email_id", "subject", "body")
    if not isinstance(emails, list) or any(
        not isinstance(email, dict) or not all(isinstance(email.get(k), str) for k in fields)
        for email in emails
    ):
        raise ValueError("Expected a list of emails with time, email_id, subject and body.")
    for email in emails:
        result = deliver(email, export_dir)
        if "reply_subject" in result:
            print("Subject:", result["reply_subject"])
        print(result["reply"], end="\n\n", flush=True)


def deliver(email, export_dir=None, *, start_thread=False):
    history_path = utils.DATA_FOLDER / "history.json"
    with FileLock(history_path.with_suffix(".lock")):
        history = load_data("history.json") if history_path.exists() else []
        result = respond_to_email(email, history, export_dir)
        if start_thread and result["decision"] == "answered" and not CASE_TAG.search(email["subject"]):
            result["case_id"] = "HHD-" + uuid.uuid4().hex[:16].upper()
            result["reply_subject"] = f"[{result['case_id']}] {email['subject']}"
        history.append({**{k: email[k] for k in ("time", "email_id", "subject", "body")}, **result})
        temp = history_path.with_suffix(".tmp")
        temp.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(history_path)
    return result


def continue_case(email, previous, export_dir):
    case_id = previous["case_id"]
    chat = PolicyChat(Path(export_dir) / case_id)
    chat.resume_email(previous)
    body = email["body"].strip()
    # These complete controls can only select reviewed events from this sender's case.
    # Free-form requests, including named exports and mixed intents, still need screening.
    if body.casefold() == "/save" or (chat.pending and body.isdecimal()):
        return case_chat_reply(chat, body, previous.get("language", "English"), previous)
    if CONTEXTUAL_SAVE.fullmatch(body):
        language = "Chinese" if re.search(r"[\u3400-\u9fff]", body) else "English"
        return case_chat_reply(chat, body, language, previous)
    english = to_english(email["body"])
    screened = redact(english["english_text"])
    safe = screened["redacted_text"]
    kind = request_kind(safe)
    if kind == "private":
        return {"case_id": case_id, "language": english["language"], "office": previous["office"],
                "decision": "refused", "policy": None, "left_out": [],
                "reply": "I can’t share private records or information from previous emails.",
                "staff_note": "The student requested private information."}
    if kind == "decision":
        office = previous["office"]
        try:
            proposed_office = classify(safe, follow_up=True)["office"]
        except ValueError:
            proposed_office = "unknown"
        if proposed_office != "unknown":
            office = proposed_office
        office_name = OFFICE_NAMES.get(office, "Husky Help Desk")
        return {"case_id": case_id, "language": english["language"], "office": office,
                "decision": "human", "policy": None, "left_out": [],
                "reply": f"A staff member from {office_name} will help with your request.",
                "staff_note": f"Staff at {office_name} should review the student's individual request."}
    # The policy chat supports Chinese directly. Preserve the original follow-up
    # and calendar intent when the English privacy pass found no identifiers.
    if english["language"].casefold() in {"chinese", "mandarin", "mandarin chinese"} and not screened["items_hidden"]:
        safe = redact(email["body"])["redacted_text"]
    return case_chat_reply(chat, safe, english["language"], previous)


def case_chat_reply(chat, message, language, previous):
    reply = chat.turn(message)
    result = {"case_id": previous["case_id"], "language": language, "office": previous["office"],
              "decision": chat.outcome, "reply": reply, "policy": chat.policy,
              "left_out": [], "staff_note": "Follow-up answered in the same case."}
    if chat.outcome == "answered":
        result["chat_context"] = chat.context()
        if chat.policy:
            result["office"] = next((p["office"] for p in load_data("policies.json")
                                     if p["title"] == chat.policy["title"]), previous["office"])
    else:
        result["policy"] = None
        result["staff_note"] = "Review the student's follow-up."
    if chat.last_export:
        result["attachment"] = chat.last_export.name
        result["reply"] = reply.splitlines()[0] + "\nAttachment: " + chat.last_export.name
        result["staff_note"] = "Attached the requested calendar event."
    return result


def respond_to_email(email, history, export_dir=None):
    subject = email["subject"]
    tag = CASE_TAG.search(subject)
    if not tag:
        return respond(subject + "\n" + email["body"], email_mode=True)

    case_id = tag.group(1).upper()
    sender = email["email_id"].strip().casefold()
    pending = next((r for r in reversed(history)
                    if r.get("case_id") == case_id and r["email_id"].strip().casefold() == sender), None)
    if pending and pending["decision"] == "answered":
        if re.fullmatch(r"(?:thanks|thank you|谢谢)[.!。！ ]*", email["body"].strip(), re.I):
            return {"language": pending["language"], "office": pending["office"], "decision": "answered",
                    "reply": "You're welcome.", "policy": None, "left_out": [],
                    "staff_note": "The sender acknowledged the reply."}
        return continue_case(email, pending, export_dir or DEFAULT_EXPORTS)
    if not pending or pending["decision"] != "clarify":
        return {"language": "unknown", "office": "unknown", "decision": "human",
                "reply": "We could not match this reply to an open request. Please send your full question in a new email.",
                "policy": None, "left_out": [], "staff_note": "No matching open case for this sender."}
    result = respond(email["body"], email_mode=True, pending=pending)
    result["case_id"] = case_id
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--export-dir", type=Path, default=DEFAULT_EXPORTS)
    args = parser.parse_args()
    if args.file:
        process_file(args.file, args.export_dir)
        return
    subject = ""
    print("Husky Help Desk | Write an email. /new starts another case, demo runs the sample inbox, quit exits.")
    while True:
        try:
            message = input("\n> ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            return
        if message.lower() in ("quit", "exit"):
            return
        if message.lower() == "demo":
            process_file(Path(__file__).parent / "data" / "test_emails.json", args.export_dir)
        elif message.lower() == "/new":
            subject = ""
            print("New email.")
        elif message:
            email = dict(time=datetime.now().astimezone().isoformat(), email_id="student@example.org",
                         subject=subject or "Quick question", body=message)
            result = deliver(email, args.export_dir, start_thread=True)
            if not subject and "reply_subject" in result:
                subject = "Re: " + result["reply_subject"]
                print("Subject:", result["reply_subject"])
            print(result["reply"])
            if result.get("attachment"):
                print("Calendar file:", (args.export_dir / result["case_id"] / result["attachment"]).resolve())
            if result["decision"] in ("human", "refused"):
                subject = ""


if __name__ == "__main__":
    main()

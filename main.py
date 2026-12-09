"""Run a JSON email batch with python main.py FILE, or open the interactive demo."""
import argparse
import json
import re
import uuid
from pathlib import Path

from filelock import FileLock

from llm import utils
from llm.clarification import get_clarifying_question, rank_followup_policies
from llm.details import extract
from llm.fact_check import review_draft
from llm.language import to_english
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


def process_file(path):
    emails = json.loads(path.read_text(encoding="utf-8"))
    fields = ("time", "email_id", "subject", "body")
    if not isinstance(emails, list) or any(
        not isinstance(email, dict) or not all(isinstance(email.get(k), str) for k in fields)
        for email in emails
    ):
        raise ValueError("Expected a list of emails with time, email_id, subject and body.")
    history_path = utils.DATA_FOLDER / "history.json"
    for email in emails:
        # Serialize the read/resolve/append cycle, including concurrent CLI runs.
        with FileLock(history_path.with_suffix(".lock")):
            history = load_data("history.json") if history_path.exists() else []
            result = respond_to_email(email, history)
            history.append({**{k: email[k] for k in fields}, **result})
            temp = history_path.with_suffix(".tmp")
            temp.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temp.replace(history_path)
        if "reply_subject" in result:
            print("Subject:", result["reply_subject"])
        print(result["reply"], end="\n\n", flush=True)


def respond_to_email(email, history):
    subject = email["subject"]
    tag = CASE_TAG.search(subject)
    if not tag:
        return respond(subject + "\n" + email["body"], email_mode=True)

    case_id = tag.group(1).upper()
    sender = email["email_id"].strip().casefold()
    pending = next((r for r in reversed(history)
                    if r.get("case_id") == case_id and r["email_id"].strip().casefold() == sender), None)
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
    args = parser.parse_args()
    if args.file:
        process_file(args.file)
        return
    print("Husky Help Desk. Type a question, demo, or quit.")
    while True:
        message = input("\n> ").strip()
        if message.lower() in ("quit", "exit"):
            return
        if message.lower() == "demo":
            process_file(Path(__file__).parent / "data" / "test_emails.json")
        elif message:
            print(respond(message)["reply"])


if __name__ == "__main__":
    main()

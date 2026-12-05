"""Run a JSON email batch with python main.py FILE, or open the interactive demo."""
import argparse
import json
from pathlib import Path

from llm.details import extract
from llm.fact_check import review_draft
from llm.language import to_english
from llm.privacy import redact
from llm.reply import draft_policy_answer, request_kind
from llm.sorter import classify
from llm.utils import load_data, save_data


OFFICE_NAMES = {
    "registrar": "Office of the Registrar",
    "international_student": "International Student Services",
    "financial_aid": "Office of Student Financial Aid",
    "it": "UW-IT",
    "housing": "Housing & Food Services",
    "unknown": "Husky Help Desk",
}


def respond(message):
    english = to_english(message)
    question = redact(english["english_text"])["redacted_text"]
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

    policies = [p for p in load_data("policies.json") if p["office"] == office]
    draft = draft_policy_answer(question, policies)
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
        decision="answered", reply="\n".join(lines),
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
    try:
        history = load_data("history.json")
    except FileNotFoundError:
        history = []
    for email in emails:
        result = respond(email["subject"] + "\n" + email["body"])
        history.append({**{k: email[k] for k in fields}, **result})
        save_data("history.json", history)
        print(result["reply"], end="\n\n", flush=True)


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

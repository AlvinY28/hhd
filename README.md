# Husky Help Desk

Husky Help Desk answers student emails using the UW policy excerpts bundled with this project. If a student writes “When do I need to pay it?”, the help desk can ask which payment they mean. Their reply stays with the same case, even when it arrives in a later batch.

## Run the sample inbox

Install Python 3 and [Ollama](https://ollama.com/), then start the local Ollama service. From the repository root, run:

```sh
ollama pull llama3.2
python -m pip install -r requirements.txt
python main.py data/test_emails.json
```

Each reply is printed in the terminal. Each input email and its result are appended to `data/history.json`, so rerunning the sample adds another set of records. For a quick standalone policy question or the built-in demo, run `python main.py` without a filename. Use the JSON batch command for case-linked email replies. This project simulates an inbox locally.

## Try a clarification

Save the following as `incoming.json` and run `python main.py incoming.json`:

```json
[
  {
    "time": "2026-12-09 09:00",
    "email_id": "student@example.org",
    "subject": "Quick question",
    "body": "When do I need to pay it?"
  }
]
```

In one local run, the reply was:

> **Subject:** [HHD-209033485E8A4FCE] Please clarify your question
>
> Are you referring to a tuition fee, rent, or something else?

To continue, save this second batch as `reply.json`. Replace the example ID with **the ID from your own run**, keep the sender address, and run `python main.py reply.json`:

```json
[
  {
    "time": "2026-12-09 09:05",
    "email_id": "student@example.org",
    "subject": "Re: [HHD-209033485E8A4FCE] Please clarify your question",
    "body": "My tuition for winter 2027."
  }
]
```

The full reply from that run was:

> Thank you for writing.<br>
> The Winter 2027 tuition due date is January 22, 2027.<br>
> Deadlines: January 22, 2027<br>
> Source: Winter 2027 aid and tuition dates, https://www.washington.edu/financialaid/applying-for-aid/key-dates/

The help desk asks at most once per case. If the student's reply is still unclear, the case goes to staff. Multiple open cases from one sender have separate IDs. A reply with an unknown ID, a closed ID, or a different sender receives a generic response. Sender matching uses the address supplied in the local input file.

## What happens to an email

- The program translates the request into English when needed and redacts identifying details before policy routing. User-facing LLM replies use local `ollama.chat()`.
- For a clear policy question, the program selects an office, drafts a reply from the bundled policy, checks the draft against the text, and includes the source. Dates and fees may be listed separately.
- Requests for private records or earlier students’ emails receive a refusal. Requests for individual decisions and questions the policies cannot resolve go to staff.
- The staff history keeps the original email, decision, reply, policy reference, omitted claims, and staff note. Clarification records also carry the case ID. Use fictional student details in shared test batches.

## Tests and complete example replies

With Ollama running and `llama3.2` installed:

```sh
python -m unittest discover -s tests -v
```

The email tests call the same batch processor as the CLI, use the real local model, and write to a temporary history. See the [test code](tests/test_clarification.py) and [full sample inputs and replies](docs/email-test-results.md). IDs are generated for each run and model wording can vary. The [ten sample emails](data/test_emails.json) exercise the original batch workflow.

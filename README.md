# Husky Help Desk

[![Watch the 51-second student walkthrough](docs/demo-preview.jpg)](docs/husky-help-desk.mp4)

A student can email “When do I need to pay it?”, clarify that they mean winter tuition, ask when the late fee starts, and save the payment deadline from the same thread. Husky Help Desk runs locally against the policy excerpts supplied with the course. The inbox simulates email delivery on one computer.

## Open the inbox

Install Python 3.10 or later and Ollama with the `llama3.2` model. On a Mac, double-click **Run HHD.command**. On another platform, activate a Python virtual environment and run:

```sh
ollama pull llama3.2
python -m pip install -r requirements.txt
python inbox.py
```

The browser opens a local inbox. Send your email and reply below the answer. A case number at the top stays with the conversation. Reload to start a fresh email. To run with a fictional address and a separate local history, use `python inbox.py --sender maya@example.org --state-dir trial`.

## Try one conversation

| Write this in the inbox | What to look for |
| --- | --- |
| When do I need to pay it? | The help desk asks which payment you mean. |
| My tuition for winter 2027. | The project policy places the deadline on January 22. The source is linked. |
| What about the late fee? | The same thread gives January 25 as the start of the fee. |
| Save the tuition deadline, please. | The attachment contains **Pay winter tuition**, January 22. Select **Open in calendar** to inspect it, then **Download .ics** to import it into your own calendar. |

When the latest answer mentions one date, “save that date” refers to that answer. When a request could refer to multiple dates, the help desk offers numbered choices. Each exported file contains one all-day event, its policy sentence, and its source. Importing the file into a personal calendar is a separate user action.

## How email is handled

The help desk translates incoming questions as needed, masks identifying details before routing, selects the relevant office, and checks its proposed answer against the policy. Replies highlight dates and fees when available. Requests for individual decisions go to staff. Requests for other students’ private information are refused.

For an email with an unclear subject and body, the help desk asks for clarification once. If the student's next reply still leaves the question unresolved, a person can take over. Case-linked follow-ups match both the case number and the sender address supplied in the local inbox. Chat context is built from public policy evidence already supplied to the student. Each email and its outcome are also logged for staff in `data/history.json`, or in the chosen state directory.

## Other ways to use the same workflow

- Run `python main.py` for a text inbox. Reply at the prompt to continue the current case, enter `/new` to start another, or `quit` to exit.
- Run `python main.py data/test_emails.json` for a batch. Each input has a time, sender address in `email_id`, subject, and body. To continue a case in a later batch, send from the same address and keep the bracketed case number in the reply subject.
- Run `python main.py incoming.json --export-dir exports` to choose where calendar attachments are saved. Each case gets a separate folder.

## Check the project

With Ollama running, use `HHD_LIVE=1 python -m unittest discover -s tests -v` on macOS/Linux. The tests exercise email clarification, sender isolation, separate cases from the same sender, follow-up questions, calendar choices, and the exported file's actual date and title. The sample inbox includes policy answers, staff referrals, and a privacy refusal. [Sample email inputs and replies](docs/email-test-results.md).

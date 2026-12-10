# Husky Help Desk

[![Watch the student inbox demonstration](docs/demo-preview.jpg)](docs/husky-help-desk.mp4)

**[Watch the 62-second demo](docs/husky-help-desk.mp4)** · English narration and captions · [Download the MP4](docs/husky-help-desk.mp4?raw=true)

Students email a campus help desk with questions about fees, deadlines and university services. A clear question gets an answer with a link to the relevant policy. If the student leaves out a detail, they can reply in the same email thread, ask a follow-up and save a deadline as a calendar event. The inbox runs locally and uses the policy excerpts included with this course project.

## Run it

Install **Python 3.10 or later** and [Ollama](https://ollama.com/download). Start Ollama, open a terminal in the folder containing this README and run:

```sh
python3 run.py
```

On Windows, use `py -3 run.py`. On first launch, the script creates a Python environment, installs the project dependencies and downloads `llama3.2` if needed. The browser opens to your local inbox. The terminal also prints the address. Keep the terminal open while using the inbox. Click **New email** for another case. Each run uses the local `.hhd-state/` folder for mail history and exports. Use `python3 run.py demo --state-dir trial` for a separate inbox.

## Two things to try

| In the student inbox | What happens |
| --- | --- |
| Set the subject to **Official transcript** and ask “How much does one official UW transcript cost?” | The first reply says **$13 per copy** and links to *Official transcripts*. |
| Click **New email**. Leave the subject as **Quick question** and ask “When do I need to pay it?” | The help desk asks which payment you mean. |
| Reply “My tuition for winter 2027.” | The same case shows the project policy and a **January 22, 2027** deadline. |
| Ask “What about the late fee?” | The reply gives **January 25, 2027**, when the late fee starts. |
| Say “Save the tuition deadline, please.” Then select **Open in calendar**. | The file preview shows one all-day event, **Pay winter tuition**, on **Friday, January 22**. **Download .ics** lets you import it into a calendar app. |

A request such as “save that date” uses the most recent answer when it identifies one event. When the request leaves multiple choices open, the student can pick one. Each calendar file includes the relevant policy text and a source link.

## What happens to each email

The desk translates incoming questions when needed, masks personal details in the text used for routing, selects an office, and checks the proposed reply against published course policy excerpts. Dates and fees appear beside the answer. Individual approvals go to staff: a request for a housing prepayment waiver, for example, gets a referral to Housing & Food Services. Requests for another student’s private records receive a refusal.

A case number connects replies from the same sender. Staff can inspect the local history in the selected state directory to see the original message, outcome, office and staff note. Use fictional messages in this classroom simulator. The inbox simulates delivery locally, and calendar import happens only when the student chooses it in their calendar app.

## Demo chapters

| Time | On screen |
| --- | --- |
| 0:00 | A new email gets a policy answer and price in one reply. |
| 0:11 | A request for an individual waiver and a request for private records receive different responses. |
| 0:21 | An unclear payment question becomes a tuition question in the same case. |
| 0:38 | “What about the late fee?” uses the earlier email for context. |
| 0:48 | The student requests the tuition date and opens the exported event. |

## Run the checks or use a batch

- `python3 run.py smoke` checks policy dates and calendar file round trips. It only needs the Python dependencies.
- `python3 run.py test` runs the full test suite, including real Ollama conversations in English and Chinese.
- With the virtual environment active, `python main.py` starts the text inbox. `python main.py data/test_emails.json --export-dir exports` processes a sample email batch and appends outcomes to local history. Each item has a time, sender, subject and body. [Sample inputs and replies](docs/email-test-results.md)

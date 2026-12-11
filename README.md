# Husky Help Desk

Students can email the desk about a UW fee, a deadline, or a campus service. A reply links to the policy it used. Students can keep asking questions in the same thread and save a deadline to their calendar. When a decision needs a person, staff can see which office should take it and how the case got there.

[![Watch the Husky Help Desk walkthrough: from the student inbox to the staff queue](docs/demo-preview.jpg)](https://raw.githubusercontent.com/AlvinY28/hhd/refs/heads/phase3/threaded-policy-calendar/docs/husky-help-desk.mp4)

**2 min 27 sec** · English narration and captions · [Open the MP4](https://raw.githubusercontent.com/AlvinY28/hhd/refs/heads/phase3/threaded-policy-calendar/docs/husky-help-desk.mp4) · [Watch in GitHub](https://github.com/user-attachments/assets/f7b3e5b7-be34-464a-9dab-01c5e774f518)

## Open the two desks

Install Python 3.10 or newer and [Ollama](https://ollama.com/download). Open Ollama, open a terminal in this repository, and run:

```sh
python3 run.py
```

The first launch installs the Python dependencies and downloads `llama3.2` if needed. The student inbox opens in your browser. Leave that terminal running. In a **second terminal**, from the same folder, open the staff inbox:

```sh
python3 run.py staff
```

On Windows, replace `python3` with `py -3`. On macOS you can also double-click **Run HHD.command** to launch the student inbox. Each command prints its local address. Both desks read the same `.hhd-state` directory. To try an empty inbox, pass the same new `--state-dir` to both commands. The staff desk is a separate, read-only local service. Use fictional student messages in this course prototype; the underlying history file contains the original emails. The replies use the policy excerpts bundled with the project.

## From one question to a calendar event

1. For a quick policy lookup, send “How much does one official UW transcript cost?” The desk replies **$13 per copy** and links to the transcript policy.
2. Choose **New email**. Ask “When do I need to pay it?” The desk asks which payment you mean. Reply “My tuition for winter 2027.” The answer gives **January 22** and a policy source. A follow-up such as “那滞纳金呢？” keeps the same term and case number. The late fee starts **January 25**.
3. Ask “Please give me both dates: when is my tuition due and on what date does its late payment fee start?” Then say **“Save that date, please.”** With two dates in the last answer, the desk lists both. Type **1**, open the calendar attachment and select **Download .ics**. It contains one all-day event, *Pay winter tuition*, on **January 22, 2027**.
4. Go back to the thread. Type **`/save`**, then **2**. This creates a separate attachment for the event, *Late tuition fee starts*, on **January 25**. Enter **0** to cancel a menu. If you know which event you want, “Save the tuition deadline, please” goes straight to the tuition attachment. The preview lets you check the date before importing it into your own calendar.

## What staff see

Try “Can you approve a waiver of my housing prepayment?” in the tuition thread. The case number stays the same and the referral goes to **Housing & Food Services**. A waiver request that leaves the office implicit stays with the office handling the case. If a student still cannot identify the topic after a clarification, a staff member takes over. Requests for another student's correspondence receive a privacy refusal.

Open the staff desk and choose **Refresh**. Filter the case queue to **Needs staff review**, then select the housing referral. Its history shows when the desk requested clarification, answered a policy question, attached a calendar event, or sent the case to an office. The staff view shows the case reference, decisions, and office; the original message bodies and sender addresses stay out of this screen. The privacy filter also masks identifiers in text prepared for internal processing while preserving surrounding words and dates.

## Walkthrough chapters

| Time | On screen |
| --- | --- |
| 0:00 | A clear email gets the price and a link to the policy. |
| 0:16 | A student clarifies the term in Chinese and asks about a late fee. |
| 0:51 | “Save that date, please.” offers two choices. The first attachment opens on January 22. |
| 1:10 | The /save command opens the second event on January 25. |
| 1:27 | A named request goes straight to the tuition date. |
| 1:35 | Individual waivers and unresolved requests go to staff. |
| 1:54 | The desk handles a records request and masks a sample email address. |
| 2:08 | Staff filter real cases and trace the housing referral. |

## Other ways to run it

- `python3 run.py smoke` runs the calendar checks using the Python dependencies.
- `python3 run.py test` runs the full suite, including live Ollama conversations. Student-facing model replies use `ollama.chat()`. Internal tasks such as translation and routing can use `ollama.generate()`.
- With the virtual environment active, run `python main.py` for the text inbox, or `python main.py data/test_emails.json --export-dir exports` for the sample email batch. [Sample inputs and replies](docs/email-test-results.md)

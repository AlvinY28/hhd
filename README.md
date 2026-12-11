# Husky Help Desk

Students can email the desk about a UW fee, a deadline, or a campus service. A reply links to the policy it used. Students can keep asking questions in the same thread and save a deadline to their calendar. When a decision needs a person, staff can see which office should take it and how the case got there.

[![Play the walkthrough: a student chooses which tuition date to save](docs/demo-preview.jpg)](https://raw.githubusercontent.com/AlvinY28/hhd/76a2aaaa744b9363707c8a1392e35b8d4f96ff31/docs/husky-help-desk.mp4)

**1 min 41 sec** · English narration and captions · [Open the MP4](https://raw.githubusercontent.com/AlvinY28/hhd/76a2aaaa744b9363707c8a1392e35b8d4f96ff31/docs/husky-help-desk.mp4) · [Watch in GitHub](https://github.com/user-attachments/assets/1f685fe0-be88-499a-a3c0-301cc7de70cc)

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

## Follow the student in the video

1. Leave the subject as **Quick question** and send “When do I need to pay it?” When the desk asks which payment you mean, reply “我说的是 2027 年冬季的学费。” (“I mean my Winter 2027 tuition.”) The answer gives the deadline and links to the policy.
2. Reply “Please give me both dates: when is my tuition due and on what date does its late payment fee start?” The tuition deadline is **January 22**. The late fee starts **January 25**.
3. Reply “Save that date, please.” With both dates in play, the desk shows two choices. Enter **1** to save *Pay winter tuition* for January 22. In the same thread, enter **/save**, then **2**, to save *Late tuition fee starts* for January 25.
4. Select **Open in calendar** on the second attachment. January 25 is highlighted. Choose **Download .ics** to save the event, then **← Email thread** to return.
5. Ask “Can you waive it for me?” A staff member in **Financial Aid** receives the request. Open the staff inbox, choose **Refresh**, and select the same case number to see the referral and its history.

### Find a moment in the recording

| Time | What to look for |
| --- | --- |
| 0:00 | A student sends a short email and clarifies the payment. |
| 0:16 | The desk replies with the tuition deadline and a policy link. |
| 0:35 | “Save that date, please.” leads to a choice. The student selects tuition. |
| 0:51 | The student types `/save` and chooses the late fee. |
| 1:08 | The student opens the calendar attachment and downloads it. |
| 1:18 | A fee waiver needs a person. |
| 1:30 | A staff member opens the same case in the queue. |

## More things to try

- **A direct answer.** Start a new email and ask “How much does one official UW transcript cost?” The desk replies **$13 per copy** and cites the transcript policy.
- **A named date.** In the tuition thread, ask “Save the tuition deadline, please.” This creates the tuition attachment directly. Enter **0** to cancel an open choice menu.
- **A different office.** “Can you approve a waiver of my housing prepayment?” sends a tuition case to **Housing & Food Services**. If a student still cannot identify the topic after clarification, a staff member takes over.
- **Privacy.** Requests for another student's correspondence receive a refusal. The staff view shows case references, decisions, and offices. It omits message bodies and sender addresses. The privacy filter masks identifiers in text prepared for internal processing.

## Other ways to run it

- `python3 run.py smoke` runs the calendar checks using the Python dependencies.
- `python3 run.py test` runs the full suite, including live Ollama conversations. Student-facing model replies use `ollama.chat()`. Internal tasks such as translation and routing can use `ollama.generate()`.
- With the virtual environment active, run `python main.py` for the text inbox, or `python main.py data/test_emails.json --export-dir exports` for the sample email batch. [Sample inputs and replies](docs/email-test-results.md)

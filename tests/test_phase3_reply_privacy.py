"""Phase 3 privacy checks for email replies.

Two kinds of tests:
- StubbedModelRedact: the LLM step (privacy.ask_llm) is replaced with a fixed answer,
  and the rest of redact() runs for real. These do not need Ollama.
- LiveModelRedact: the real llama3.2 model runs. Set HHD_LIVE=1 (python3 run.py test does this).

Run only this file:  .venv/bin/python -m unittest discover -s tests -p 'test_phase3_reply_privacy.py' -v
Only example addresses (example.org) are used.
"""
import os
import unittest
from unittest.mock import patch

from llm import privacy

EMPTY = {"names": [], "student_numbers": [], "phones": [], "emails": [], "uw_terms": []}


def llm_answer(**lists):
    answer = {}
    for key in EMPTY:
        answer[key] = list(lists.get(key, []))
    return answer


def redact_with(text, **lists):
    with patch.object(privacy, "ask_llm", return_value=llm_answer(**lists)):
        return privacy.redact(text)


class StubbedModelRedact(unittest.TestCase):
    """The model step is stubbed; redact() itself runs for real."""

    def test_english_email_keeps_period_and_question(self):
        text = "Please reply to maya@example.org. Is January 22 the deadline?"
        for emails in ([], ["maya@example.org"]):
            result = redact_with(text, emails=emails)
            self.assertEqual(result["redacted_text"], "Please reply to [EMAIL]. Is January 22 the deadline?")
            self.assertEqual(result["items_hidden"], 1)

    def test_email_touching_chinese_keeps_punctuation_and_date(self):
        text = "请联系maya@example.org，学费截止日是2027-01-22。"
        for emails in ([], ["maya@example.org"]):
            result = redact_with(text, emails=emails)
            self.assertEqual(result["redacted_text"], "请联系[EMAIL]，学费截止日是2027-01-22。")
            self.assertEqual(result["items_hidden"], 1)

    def test_model_copies_chinese_text_around_email(self):
        text = "请联系maya@example.org，学费截止日是2027-01-22。"
        result = redact_with(text, emails=[text])
        self.assertEqual(result["redacted_text"], "请联系[EMAIL]，学费截止日是2027-01-22。")

    def test_multiline_reply_with_repeated_email(self):
        text = ("Hi,\n请联系maya@example.org，或者maya@example.org。\n"
                "> On Monday maya@example.org wrote:\n> When is tuition due for winter 2027?")
        result = redact_with(text, emails=["maya@example.org"])
        self.assertNotIn("maya@example.org", result["redacted_text"])
        self.assertEqual(result["redacted_text"].count("[EMAIL]"), 3)
        self.assertEqual(result["items_hidden"], 3)
        self.assertIn("When is tuition due for winter 2027?", result["redacted_text"])

    def test_two_different_emails_in_one_chinese_word(self):
        text = "请回复maya@example.org或leo.chen+uw@example.org谢谢"
        result = redact_with(text)
        self.assertEqual(result["redacted_text"], "请回复[EMAIL]或[EMAIL]谢谢")

    def test_names_phones_student_numbers_and_uw_terms_still_work(self):
        text = "Hi, I'm Sam Lee, student number 2412345. Call 206-555-0142. My MyUW and Husky Card stopped working."
        result = redact_with(text, names=["Sam Lee", "Husky Card"])
        self.assertEqual(result["redacted_text"],
                         "Hi, I'm [NAME], student number [STUDENT_NUMBER]. Call [PHONE]. "
                         "My MyUW and Husky Card stopped working.")

    def test_dates_and_school_years_are_not_hidden(self):
        text = "Is 2027-01-22 the tuition deadline for 2027-2028? 学费截止日是2027-01-22。"
        result = redact_with(text)
        self.assertEqual(result["redacted_text"], text)
        self.assertEqual(result["items_hidden"], 0)

    def test_not_an_email(self):
        for text in ["Meet me @ 3pm.", "my handle is @maya", "maya@localhost"]:
            self.assertEqual(redact_with(text)["redacted_text"], text)


@unittest.skipUnless(os.environ.get("HHD_LIVE") == "1", "set HHD_LIVE=1 to run with Ollama")
class LiveModelRedact(unittest.TestCase):
    """The real llama3.2 model runs in redact()."""

    def test_live_email_touching_chinese(self):
        result = privacy.redact("请联系maya@example.org，学费截止日是2027-01-22。")
        self.assertEqual(result["redacted_text"], "请联系[EMAIL]，学费截止日是2027-01-22。")

    def test_live_english_email(self):
        result = privacy.redact("Please reply to maya@example.org. Is January 22 the deadline?")
        self.assertEqual(result["redacted_text"], "Please reply to [EMAIL]. Is January 22 the deadline?")


if __name__ == "__main__":
    unittest.main()

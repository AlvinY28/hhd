"""Language follow-up tests.

Mocked tests (class MockedTranslation) replace ollama.generate and run without Ollama.
Live tests (class LiveLanguage, LiveEmailFlow) call the real local llama3.2 model.
"""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import main
from llm import language, utils


def fake(*answers):
    """Return an ollama.generate stand-in that replays JSON translations in order."""
    calls = []

    def generate(**kwargs):
        calls.append(kwargs)
        language_name, english = answers[min(len(calls), len(answers)) - 1]
        return {"response": json.dumps({"language": language_name, "english_text": english})}
    generate.calls = calls
    return generate


class MockedTranslation(unittest.TestCase):
    ZH = "我说的是 2027 年冬季的学费。"

    def run_with(self, text, *answers):
        gen = fake(*answers)
        with patch.object(language.ollama, "generate", gen):
            try:
                return language.to_english(text), gen
            except ValueError as error:
                return error, gen

    def test_wrong_year_is_retried_then_accepted(self):
        result, gen = self.run_with(self.ZH, ("Chinese", "I mean winter 2026 tuition."),
                                    ("Chinese", "I mean winter 2027 tuition."))
        self.assertEqual(result, {"language": "Chinese", "english_text": "I mean winter 2027 tuition."})
        self.assertEqual(len(gen.calls), 2)
        self.assertIn("2027", gen.calls[1]["prompt"])

    def test_missing_year_is_not_silently_accepted(self):
        result, gen = self.run_with(self.ZH, ("Chinese", "I mean the winter tuition."))
        self.assertIsInstance(result, ValueError)
        self.assertEqual(len(gen.calls), 3)

    def test_three_bad_years_fail_with_original_error(self):
        result, _ = self.run_with(self.ZH, ("Chinese", "winter 2072 tuition"))
        self.assertEqual(str(result), "Failed to get a valid response after 3 tries")

    def test_followup_without_year_gets_no_invented_year(self):
        result, gen = self.run_with("那滞纳金呢？", ("Chinese", "What about the late fee for 2027?"),
                                    ("Chinese", "What about the late fee?"))
        self.assertEqual(result["english_text"], "What about the late fee?")
        self.assertEqual(len(gen.calls), 2)

    def test_short_followup_must_keep_late_fee(self):
        result, _ = self.run_with("那滞纳金呢？", ("Chinese", "What is the tuition fee?"))
        self.assertIsInstance(result, ValueError)

    def test_spanish_tuition_not_registration(self):
        text = "Me refiero a la matrícula de invierno de 2027."
        result, gen = self.run_with(text, ("Spanish", "I mean the winter 2027 registration."),
                                    ("Spanish", "I mean the winter 2027 tuition."))
        self.assertIn("tuition", result["english_text"])
        self.assertEqual(len(gen.calls), 2)

    def test_english_passthrough_and_return_fields(self):
        text = "My tuition for winter 2027."
        result, gen = self.run_with(text, ("English", "garbled"))
        self.assertEqual(result, {"language": "English", "english_text": text})
        self.assertEqual(len(gen.calls), 1)

    def test_identifier_protection_still_works(self):
        text = "Mi I-20 vence en 2027."
        redo = SimpleNamespace(response="My I-20 expires in 2027.")
        calls = []

        def generate(**kwargs):
            calls.append(kwargs)
            if "system" in kwargs and "literally" in kwargs["system"]:
                return redo
            return {"response": json.dumps({"language": "Spanish", "english_text": "My form expires in 2027."})}
        with patch.object(language.ollama, "generate", generate):
            result = language.to_english(text)
        self.assertEqual(result["english_text"], "My I-20 expires in 2027.")
        self.assertEqual(len(calls), 2)


class LiveLanguage(unittest.TestCase):
    """Real llama3.2 through ollama.generate."""

    def test_chinese_tuition_winter_2027(self):
        out = language.to_english("我说的是 2027 年冬季的学费。")
        text = out["english_text"].lower()
        self.assertEqual(out["language"], "Chinese")
        self.assertTrue("2027" in text and "winter" in text and "tuition" in text, out)

    def test_spanish_tuition_winter_2027(self):
        out = language.to_english("Me refiero a la matrícula de invierno de 2027.")
        text = out["english_text"].lower()
        self.assertEqual(out["language"], "Spanish")
        self.assertTrue("2027" in text and "winter" in text and "tuition" in text, out)

    def test_short_followups_stay_late_fee(self):
        for source in ("那滞纳金呢？", "¿Y la multa por pago tardío?"):
            out = language.to_english(source)
            self.assertRegex(out["english_text"].lower(), r"late", out)
            self.assertNotRegex(out["english_text"], r"\b(19|20)\d{2}\b", out)
            self.assertEqual(set(out), {"language", "english_text"})


class LiveEmailFlow(unittest.TestCase):
    """Real models end to end: Spanish clarification, Spanish short follow-up, English save."""

    def test_spanish_supplement_then_short_followup(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "policies.json").write_text(json.dumps(utils.load_data("policies.json")))
            with patch.object(utils, "DATA_FOLDER", root):
                def send(subject, body):
                    return main.deliver(dict(time="12:00", email_id="maya@example.org", subject=subject, body=body),
                                        root / "exports")
                first = send("Quick question", "When do I need to pay it?")
                self.assertEqual(first["decision"], "clarify")
                subject = "Re: " + first["reply_subject"]
                tuition = send(subject, "Me refiero a la matrícula de invierno de 2027.")
                fee = send(subject, "¿Y la multa por pago tardío?")
                history = utils.load_data("history.json")
                print("\n[live] supplement original:", history[1]["body"], "| language:", tuition["language"])
                print("[live] tuition reply:", tuition["reply"].splitlines()[1])
                print("[live] follow-up original:", history[2]["body"], "| language:", fee["language"])
                print("[live] fee reply:", fee["reply"].splitlines()[1])
                self.assertIn("January 22", tuition["reply"])
                self.assertIn("January 25", fee["reply"])
                self.assertEqual({tuition["case_id"], fee["case_id"]}, {first["case_id"]})


if __name__ == "__main__":
    unittest.main()

import unittest
from llm.clarification import explicitly_unsure


class UnclearReplyTests(unittest.TestCase):
    def test_admission_without_a_topic(self):
        for text in ("I’m still not sure what it’s called.", "Sorry, I don't know the name.", "Not sure."):
            with self.subTest(text=text):
                self.assertTrue(explicitly_unsure(text))

    def test_uncertainty_with_a_real_topic_remains_actionable(self):
        for text in ("I'm not sure when tuition is due.", "I don't know the name, but it was for housing."):
            with self.subTest(text=text):
                self.assertFalse(explicitly_unsure(text))

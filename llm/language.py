"""HHD.E Language: finds the language of a student's question and translates it to English.

Function: to_english(text)

Input:
    text (str): the question, in any language.
    Sample: "¿Cuál es la fecha límite para la FAFSA?"

Output (dict):
    language (str): the language name in English, such as "English", "Spanish" or "Korean".
    english_text (str): the question in English (the same text if it is already English).
                        UW names such as FAFSA, MyUW, Register.UW, Duo and I-20 stay exactly the same.
    Sample: {"language": "Spanish", "english_text": "What is the deadline for the FAFSA?"}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/language.py      Score it: python3 score.py language
"""
import re

import ollama

# This lets the file work both as "python3 llm/language.py" and as "from llm.language import ...".
if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction = """You are a language detection and translation assistant for the University of Washington Husky Help Desk.
Your task is to identify the language of a student's question and translate it into English if necessary.
If the question is already in English, keep the original text exactly as written.
Return the detected language and the English text."""

context = """Identify the language of the student's question and use its English name, such as English, Spanish, Chinese, or French.
Translate non-English questions into natural and accurate English without changing their original meaning.
Keep university-specific names and terms such as FAFSA, MyUW, Registrar, Duo, and I-20 exactly as written.
Translate every sentence in the subject and body. Immigration terms such as F-1, OPT and travel signature must retain their precise meaning.
Preserve all names, dates, numbers, and other important details from the original question.
Do not add, remove, or invent any information.
If the question is already in English, preserve the entire original text exactly, including spelling, punctuation, and capitalization.
For non-English questions, english_text must contain an English translation, not a copy of the original non-English question."""

examples = """Example 1:
Question: ¿Cuándo vence mi I-20?
Output: {"language": "Spanish", "english_text": "When does my I-20 expire?"}

Example 2:
Question: 我无法登录 MyUW。
Output: {"language": "Chinese", "english_text": "I cannot log in to MyUW."}

Example 3:
Question: hey!! i cant login to MyUW???
Output: {"language": "English", "english_text": "hey!! i cant login to MyUW???"}

Example 4:
Question: Mon rendez-vous avec le Registrar est le 15 décembre à 10h30.
Output: {"language": "French", "english_text": "My appointment with the Registrar is on December 15 at 10:30 AM."}"""

output_format = """Return only a valid JSON object with exactly two keys:
"language": the detected language name in English, as a string.
"english_text": the English translation of the question, as a string.

Use this exact JSON structure:
{
  "language": "Spanish",
  "english_text": "When does my I-20 expire?"
}

Do not include explanations, Markdown code blocks, or any text outside the JSON object."""


def build_prompt(text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {text}
Output:</query>"""
    return prompt


def to_english(text):
    # Build the prompt using the student's question.
    prompt = build_prompt(text)

    # Retry up to three times if the response is invalid.
    for attempt in range(3):
        # Generate a JSON response using Llama 3.2.
        response = ollama.generate(
            model="llama3.2",
            system="Translate the entire input faithfully, including its subject. Preserve every abbreviation. Return the requested JSON.",
            prompt=prompt,
            format="json",
            options={"num_predict": 500, "temperature": 0}
        )

        # Convert the JSON response into a Python dictionary.
        result = read_json(response["response"])

        # Check the required fields.
        language = result.get("language")
        english_text = result.get("english_text")

        if type(language) == str and type(english_text) == str and english_text.strip():
            # Preserve the original text if it is already English.
            if language == "English":
                english_text = text

            identifiers = re.findall(r"\b(?:F-1|J-1|I-20|DS-2019|OPT|CPT|FAFSA|WASFA|MyUW|MyISSS|NetID|Duo)\b", text)
            if any(term not in english_text for term in identifiers):
                translation = ollama.generate(
                    model="llama3.2",
                    system=("Translate the entire email literally into English, including its subject. "
                            "Keep all initials, technical terms, names, dates and numbers unchanged. "
                            "Translate every sentence. In immigration questions, firma de viaje means travel signature. "
                            f"Keep these identifiers verbatim: {', '.join(identifiers)}. Output only the translation."),
                    prompt=text, options={"temperature": 0, "num_predict": 500},
                )
                english_text = translation.response.strip()
                if not english_text or any(term not in english_text for term in identifiers):
                    continue
            return {"language": language, "english_text": english_text}

    # Raise an error if all three attempts fail.
    raise ValueError("Failed to get a valid response after 3 tries")


if __name__ == "__main__":
    text = input("Question: ")
    print(to_english(text))

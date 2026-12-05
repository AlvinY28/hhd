"""HHD.C Fact Checking: checks each sentence of a draft answer against the UW policy text.

Function: check_answer(answer, policy_text)

Input:
    answer (str): the draft answer in English.
    policy_text (str): the policy text the answer must be based on.
    Sample: "An official transcript costs $13. You can pick it up at the office.",
            "An official transcript costs $13 for each copy. Paper transcripts can no longer be picked up."

Output (dict):
    status (str): supported if every sentence is supported, otherwise needs_review.
    checks (list of dict): one for each sentence, with:
        claim (str): the sentence.
        status (str): supported if the policy states the same fact, otherwise unsupported.
    Sample: {"status": "needs_review",
             "checks": [{"claim": "An official transcript costs $13.", "status": "supported"},
                        {"claim": "You can pick it up at the office.", "status": "unsupported"}]}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/fact_check.py      Score it: python3 score.py fact_check
"""
import re

import ollama

# This lets the file work both as "python3 llm/fact_check.py" and as "from llm.fact_check import ...".
if __package__:
    from .utils import split_sentences, read_json
else:
    from utils import split_sentences, read_json

STATUSES = ["supported", "unsupported"]

instruction = """Read the policy. Decide if a reader can conclude that the sentence is true from this policy."""

context = """Supported means the policy gives enough information for this claim.
The sentence can use synonyms, change the word order, or state just one of the things in the policy.
Pay attention to who, when, where, how much, and exceptions. If a detail changes meaning,
or the policy gives no evidence for it, the label is unsupported."""

examples = """Policy: Studio access is free on Fridays and Mondays.
Sentence: On Mondays you can use the studio for free.
Output: {"status":"supported"}
Policy: Studio access is free on Fridays and Mondays.
Sentence: On Sundays you can use the studio for free.
Output: {"status":"unsupported"}
Policy: Studio access is free on Fridays and Mondays.
Sentence: The studio provides painting supplies.
Output: {"status":"unsupported"}
Policy: Visitors must leave by dusk.
Sentence: Guests cannot stay past dusk.
Output: {"status":"supported"}"""

output_format = """Respond with {"status":"supported"} or {"status":"unsupported"}."""


def build_prompt(sentence, policy_text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Policy: {policy_text}
Sentence: {sentence}
Output:</query>"""
    return prompt


def check_sentence(sentence, policy_text):
    prompt = build_prompt(sentence, policy_text)
    attempts = 0
    while attempts < 3:
        output = ollama.generate(
            model="llama3.2", prompt=prompt, format="json",
            options={"num_predict": 500, "temperature": 0},
        )
        status = read_json(output.response).get("status")
        if status in STATUSES:
            return status
        attempts += 1
        prompt += '\nUse exactly one of the two allowed status labels.'
    raise ValueError("Could not get a valid sentence status after three attempts.")


FACT_CHECK_INSTRUCTION = (
    "Decide if the policy supports this claim. A claim need only state one fact in the policy "
    "and can use different words. Ignore unrelated information. Compare amounts AND their units "
    "(per item versus total), conditions, and exceptions. Missing evidence or a changed detail "
    "makes a claim unsupported."
)


def comparison_prompt(sentence, policy_text):
    return f"Policy:\n{policy_text}\n\nClaim:\n{sentence}\n\nExplain briefly, then label the claim."


def compare_meaning(sentence, policy_text):
    schema = {
        "type": "object",
        "properties": {
            "comparison": {"type": "string"},
            "status": {"type": "string", "enum": list(STATUSES)},
        },
        "required": ["comparison", "status"],
    }
    prompt = comparison_prompt(sentence, policy_text)
    attempts = 0
    while attempts < 3:
        output = ollama.generate(
            model="llama3.2", system=FACT_CHECK_INSTRUCTION, prompt=prompt, format=schema,
            options={"num_predict": 256, "temperature": 0},
        )
        status = read_json(output.response).get("status")
        if status in STATUSES:
            return status
        attempts += 1
        # A long comparison can use the token budget before the label is generated.
        schema = {
            "type": "object",
            "properties": {"status": {"type": "string", "enum": list(STATUSES)}},
            "required": ["status"],
        }
        prompt += "\nReturn only the status label in the JSON object."
    raise ValueError("Could not get a valid status after three attempts.")


def content_words(text):
    stop_words = {"a", "an", "the", "at", "in", "to", "of", "for", "is", "has", "your"}
    words = set(re.findall(r"\w+", text.casefold())) - stop_words
    return {word.removesuffix("ing") if len(word) > 5 else word for word in words}


def check_answer(answer, policy_text):
    policy_sentences = split_sentences(policy_text)
    checks = []
    for sentence in split_sentences(answer):
        status = "supported"
        if sentence not in policy_sentences:
            status = check_sentence(sentence, policy_text)
            quantifier = re.search(r"\b(together|combined|in total|always|guarantees?)\b", sentence, re.I)
            if status == "supported" and quantifier:
                status = compare_meaning(sentence, policy_text)
            elif status == "unsupported" and not quantifier and not re.search(r"(?<![\w-])\d", sentence):
                terms = content_words(sentence)
                closest = max(policy_sentences, key=lambda p: len(terms & content_words(p)), default="")
                if terms and len(terms & content_words(closest)) >= 0.7 * len(terms):
                    # The matching sentence guides attention. Keep all conditions and exceptions in view.
                    evidence = f"{policy_text}\nMost relevant sentence: {closest}"
                    status = compare_meaning(sentence, evidence)
        checks.append({"claim": sentence, "status": status})
    overall = "supported" if all(c["status"] == "supported" for c in checks) else "needs_review"
    return {"status": overall, "checks": checks}


def review_draft(question, answer, policy_text, office):
    """Build the student reply and the fields needed by the staff history writer."""
    checks = check_answer(answer, policy_text)["checks"]
    supported = [item["claim"] for item in checks if item["status"] == "supported"]
    left_out = [item["claim"] for item in checks if item["status"] == "unsupported"]
    reply = " ".join(supported)
    if reply and left_out:
        # Removing the only sentence about the question leaves a true but useless reply.
        evidence = ollama.generate(
            model="llama3.2",
            system=("Read the passage and answer the question using only the passage. "
                    "If the passage does not answer the question, output UNKNOWN. "
                    "Do not infer an answer from silence. Use a short direct quotation for any other answer."),
            prompt=f"Passage: {reply}\nQuestion: {question}",
            options={"temperature": 0, "num_predict": 96},
        ).response.strip().strip('"')
        if not evidence or evidence == "UNKNOWN" or evidence.casefold() not in reply.casefold():
            reply = ""
    if reply:
        return {"decision": "answered", "reply": reply, "left_out": left_out}
    return {
        "decision": "human",
        "reply": f"A staff member from the {office} office will help with your question.",
        "left_out": left_out,
    }


if __name__ == "__main__":
    answer = input("Answer: ")
    policy = "An official transcript costs $13 for each copy. Paper transcripts can no longer be picked up."
    print(check_answer(answer, policy))

"""HHD.A Sorter: decides which UW office should answer a student's question, and how urgent it is.

Function: classify(message)

Input:
    message (str): the question in English, with personal details hidden.
    Sample: "How do I get a travel signature on my I-20 before my flight next week?"

Output (dict):
    office (str): registrar, international_student, financial_aid, it, housing or unknown.
    urgency (str): high, normal or low.
    reason (str): one short sentence that explains the choice.
    Sample: {"office": "international_student", "urgency": "high",
             "reason": "Travel signatures are given by International Student Services."}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/sorter.py      Score it: python3 score.py sorter
"""
import ollama

# This lets the file work both as "python3 llm/sorter.py" and as "from llm.sorter import ...".
if __package__:
    from .utils import read_json
else:
    from utils import read_json

OFFICES = ["registrar", "international_student", "financial_aid", "it", "housing", "unknown"]
URGENCIES = ["high", "normal", "low"]

instruction = """You are a UW student help desk sorter. Choose the one office best able to answer the student's main question, assign urgency, and give a short reason."""

context = """Choose the office based on what the student needs help with, not just a keyword.
registrar: course registration, adding or dropping courses, academic records and transcripts.
international_student: international student immigration matters, F-1 status, I-20 or DS-2019, travel signatures, and permission for a reduced course load.
financial_aid: FAFSA, WASFA, grants, loans, scholarships, and financial aid payments toward tuition.
it: technical problems with UW accounts, NetID passwords, sign-in, Duo, and campus systems.
housing: university residence halls, housing applications, deposits, cancellations, and housing agreements.
unknown: questions outside these offices, or too vague to identify an office.
When a question mentions several topics, pick the office responsible for the action being requested. For example, a login problem with a housing portal is IT, while a question about a housing application payment is housing. F-1 permission to study part-time is international_student, while changing a course registration is registrar.
Use high for an imminent deadline or urgent problem, low for a general question with no time pressure, and normal otherwise. Do not assume an unstated deadline."""

examples = """Question: Where can I request proof of my enrollment?
Output: {"office": "registrar", "urgency": "low", "reason": "The registrar handles enrollment records."}
Question: I need permission to work under my F-1 status.
Output: {"office": "international_student", "urgency": "normal", "reason": "International Student Services handles F-1 matters."}
Question: How do I apply for a grant to help pay for school?
Output: {"office": "financial_aid", "urgency": "low", "reason": "Financial aid handles grants."}
Question: My university account is locked and I have an online exam today.
Output: {"office": "it", "urgency": "high", "reason": "UW-IT helps with account access."}
Question: How can I end my residence hall agreement?
Output: {"office": "housing", "urgency": "normal", "reason": "Housing handles residence hall agreements."}
Question: Where can I find a good hiking trail?
Output: {"office": "unknown", "urgency": "low", "reason": "The listed offices do not handle hiking advice."}"""

output_format = """Return only a JSON object with exactly these keys: "office", "urgency", and "reason". Office must be one of registrar, international_student, financial_aid, it, housing, unknown. Urgency must be high, normal, or low. Reason must be a short nonempty sentence."""


def build_prompt(message):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {message}
Output:</query>"""
    return prompt


def classify(message, *, follow_up=False):
    prompt = build_prompt(message)
    options = {"num_predict": 500}
    if follow_up:
        prompt = (
            "Route this follow-up using only the new message. Choose an office only if "
            "the requested action has a clear, explicitly named topic. Use unknown for "
            "references to an unspecified earlier topic, or if the responsible office "
            "is unclear. Mentions unrelated to the requested action do not count.\n"
            "Examples: 'Can you waive it for me?' -> unknown. "
            "'Can you approve a waiver of my housing prepayment?' -> housing.\n\n"
            + prompt
        )
        options["temperature"] = 0
    attempts = 0

    # Ask again if the response is not usable.
    while attempts < 3:
        output = ollama.generate(model="llama3.2", prompt=prompt, format="json",
                                 options=options)
        answer = read_json(output.response)
        office = answer.get("office")
        urgency = answer.get("urgency")
        reason = answer.get("reason")
        if (isinstance(office, str) and office in OFFICES and
                isinstance(urgency, str) and urgency in URGENCIES and
                isinstance(reason, str) and reason.strip()):
            return {"office": office, "urgency": urgency, "reason": reason}
        attempts = attempts + 1

    raise ValueError("Could not classify the question after three attempts")


if __name__ == "__main__":
    message = input("Question: ")
    print(classify(message))

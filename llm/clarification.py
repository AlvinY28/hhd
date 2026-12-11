"""Ask for a missing topic without treating gaps in policy coverage as ambiguity."""
import json
import re

import ollama


def explicitly_unsure(reply):
    """Recognize a standalone admission that the student cannot identify the item."""
    text = " ".join(reply.casefold().replace("’", "'").split()).strip(" .!?")
    return bool(re.fullmatch(
        r"(?:sorry[, ]+)?(?:i(?:'m| am) (?:still )?(?:not sure|unsure)|"
        r"i (?:still )?(?:don't|do not) know|no idea|not sure|i can't remember)"
        r"(?: (?:what (?:it(?:'s| is) called|the (?:name|item) is)|which one|the name))?",
        text,
    ))


def extract_topic(question):
    """Ask for a topic supported by the student's words."""
    instruction = (
        "Identify what the student is asking about, including non-university topics. "
        "Copy a short phrase verbatim from the student's words naming the thing or "
        "activity. An implied topic, generic subject line or pronoun does not count. "
        "Name the service or item, not the attribute the student wants to learn "
        "(such as its price, timing, or location). If no item is named, write UNKNOWN. "
        "Use all the student's messages, including their latest clarification. "
        "Return only the copied phrase or UNKNOWN."
    )
    examples = [
        ("Can I renew it?", "UNKNOWN"),
        ("Library card renewal\nCan I renew it?", "Library card"),
        ("Where can I repair a bicycle?", "bicycle"),
        ("Which one of the options do I pick?", "UNKNOWN"),
        ("Where should I send it?", "UNKNOWN"),
    ]
    messages = [{"role": "system", "content": instruction}]
    for message, topic in examples:
        messages.extend([{"role": "user", "content": message},
                         {"role": "assistant", "content": topic}])
    messages.append({"role": "user", "content": question})
    response = ollama.chat(model="llama3.2", messages=messages,
                           options={"temperature": 0, "num_predict": 40})
    topic = response.message.content.strip().strip('"').strip(".")
    if topic and topic.upper() != "UNKNOWN" and topic.casefold() not in question.casefold():
        # The model sometimes paraphrases. Require an actual supporting word
        # rather than accepting a guessed topic or rejecting a valid inflection.
        words = list(dict.fromkeys(re.findall(r"[\w-]+", question)))
        correction = ollama.chat(
            model="llama3.2", options={"temperature": 0},
            messages=[{"role": "system", "content": "Select a word in the email that directly "
                       "supports the proposed topic. Choose UNKNOWN if the topic was inferred."},
                      {"role": "user", "content": json.dumps({"email": question, "topic": topic})}],
            format={"type": "string", "enum": ["UNKNOWN", *words]},
        )
        topic = json.loads(correction.message.content)
    return topic


def get_clarifying_question(question):
    """Return one follow-up when the subject and body leave the topic unspecified."""
    # A demonstrative plus a generic noun points back to a topic just like "it".
    # Keep any named service elsewhere in the subject or body for the model.
    topic_input = re.sub(r"\b(?:this|that)\s+(?:amount|payment|fee|item|thing|issue|request)\b",
                         "it", question, flags=re.I)
    topic = extract_topic(topic_input)
    if topic:
        # In a selection question the thing being requested is not itself the
        # context for selecting it. Look for a separate purpose or qualifier.
        selection = re.search(r"\b(?:which|what)\s+" + re.escape(topic) + r"\b", question, re.I)
        if selection:
            remaining = question[:selection.start()] + question[selection.end():]
            topic = extract_topic(remaining)
    placeholders = {"it", "this", "that", "these", "those", "them", "something"}
    has_placeholder = any(word != "IT" and word.lower() in placeholders for word in topic.split())
    if topic and topic.upper() != "UNKNOWN" and not has_placeholder and topic.casefold() in question.casefold():
        return None
    reply = ollama.chat(
        model="llama3.2", options={"temperature": 0, "num_predict": 64},
        messages=[{"role": "system", "content":
                   "Ask one short polite question to find out which topic or service the "
                   "student means. Do not guess, answer, or request personal identifiers."},
                  {"role": "user", "content": question}],
    ).message.content.strip()
    return reply if reply.endswith("?") else "Which topic or service do you need help with?"


def rank_followup_policies(reply, policies):
    """Prefer titles named in the clarification; rarer shared words carry more weight."""
    def words(text):
        return {w.removesuffix("s") for w in re.findall(r"[\w-]+", text.casefold())
                if len(w) > 2 and w not in {"the", "and", "for", "with", "from"}}

    terms = words(reply)
    titles = [words(p["title"]) for p in policies]
    weights = {t: 1 / sum(t in title for title in titles)
               for t in terms if any(t in title for title in titles)}
    scores = [sum(weights[t] for t in terms & title) for title in titles]
    highest = max(scores, default=0)
    return [p for p, score in zip(policies, scores) if score == highest]

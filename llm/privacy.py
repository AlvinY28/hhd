"""HHD.B Privacy: hides names, student numbers, phone numbers and email addresses before a question is saved.

Function: redact(text)

Input:
    text (str): a student's question in English.
    Sample: "I am Sam Lee, student number 2412345. How do I reset my UW NetID password?"

Output (dict):
    redacted_text (str): the text with each item replaced by [NAME], [STUDENT_NUMBER], [PHONE] or [EMAIL].
                         Names of UW offices, websites and systems (such as MyUW) stay.
    items_hidden (int): how many items were hidden.
    Sample: {"redacted_text": "I am [NAME], student number [STUDENT_NUMBER]. How do I reset my UW NetID password?",
             "items_hidden": 2}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/privacy.py      Score it: python3 score.py privacy
"""
import ollama

# This lets the file work both as "python3 llm/privacy.py" and as "from llm.privacy import ...".
if __package__:
    from .utils import read_json
else:
    from utils import read_json

PLACEHOLDERS = {"names": "[NAME]", "student_numbers": "[STUDENT_NUMBER]", "phones": "[PHONE]", "emails": "[EMAIL]"}
# The LLM sometimes lists these words as names. They are never names, so never hide them.
NOT_NAMES = ["someone", "somebody", "anyone", "everyone", "nobody", "neighbor", "neighbors",
             "owner", "resident", "residents", "we", "they", "i", "me", "my"]

# More words that start with a capital letter but are not names (greetings, months, days, languages ...).
COMMON_WORDS = ["hi", "hello", "hey", "dear", "thanks", "thank", "you", "regards", "best", "cheers", "sincerely",
                "from", "name", "student", "number", "email", "phone", "please", "help", "question", "my", "the",
                "a", "an", "and", "or", "is", "am", "this", "it", "can", "how", "what", "when", "where", "why",
                "do", "does", "will", "should", "could", "would", "if", "but", "so", "also", "today", "tomorrow",
                "yesterday", "autumn", "fall", "winter", "spring", "summer", "quarter",
                "january", "february", "march", "april", "may", "june", "july", "august", "september",
                "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
                "saturday", "sunday", "english", "chinese", "korean", "spanish", "japanese", "american",
                "china", "korea", "india", "mexico", "japan", "america", "us", "u.s.", "usa",
                "professor", "prof", "dr", "mr", "mrs", "ms", "advisor", "adviser", "roommate", "friend",
                "mom", "dad", "mother", "father", "team", "office", "staff", "university", "washington",
                "computer", "science", "engineering", "department", "school", "college", "program", "center",
                "services", "service", "hall", "building", "library", "law", "business", "design", "information",
                "data", "health", "career", "writing", "studies", "major", "minor", "course", "class",
                "fee", "fees", "registration", "letter", "card", "portal", "account", "form", "drop", "late",
                "payment", "period", "housing", "tuition", "visa", "aid", "financial", "travel", "signature",
                "policy", "application", "exam", "final", "finals", "week", "break", "room", "here",
                "call", "text", "contact", "reply", "write", "send", "message", "reach", "ask", "tell", "need",
                "want", "is", "are", "was", "has", "have", "my", "our", "your", "his", "her", "their", "there",
                "i'm", "i've", "i'd", "i'll", "im"]

TITLES = ["prof", "professor", "dr", "mr", "mrs", "ms", "miss", "dean"]

# UW offices, websites and systems. They must stay in the text, so they are never hidden.
UW_TERMS = ["MyUW", "Register.UW", "Canvas", "Duo", "UW NetID", "NetID", "UW-IT", "UW IT", "Identity.UW",
            "Husky Card", "Husky OnNet", "Husky", "MyPlan", "MyISSS", "ISS", "International Student Services",
            "FAFSA", "WASFA", "I-20", "F-1", "J-1", "DS-2019", "OPT", "CPT", "SEVIS", "Parchment", "StarRez",
            "Workday", "Zoom", "Outlook", "Office 365", "eduroam", "Gradescope", "Panopto", "Handshake",
            "Registrar", "Office of the Registrar", "Financial Aid", "Student Financial Aid", "Office of Student Financial Aid",
            "HFS", "Housing & Food Services", "Housing and Food Services", "residence halls", "residence hall",
            "Hall Health", "HUB", "Husky Union Building", "Suzzallo", "Odegaard", "GIX", "UW Bothell",
            "UW Tacoma", "UW Seattle", "Seattle", "Bothell", "Tacoma", "Redmond", "McCarty Hall",
            "Lander Hall", "Terry Hall", "Maple Hall", "Alder Hall", "Elm Hall", "Mercer Court", "Stevens Court",
            "Technology Service Center", "UW", "University of Washington", "transcript", "winter quarter",
            "Change of Registration Fee", "Late Course Drop Period", "Current Quarter Drop", "Late Payment Fee",
            "StarRez Housing Portal", "Find your UW NetID", "Odegaard Library", "Suzzallo Library"]

instruction = """You are a privacy assistant for the Husky Help Desk at the University of Washington (UW).
Read a student's question and LIST the personal details in it. Do not rewrite or answer the question.
Copy every item exactly as it is written in the question, letter for letter."""

context = """Personal details to list:
- names: the full name of a real person, such as a student, a parent or a professor ("Sam Lee", "Prof. Ana Ruiz" -> "Ana Ruiz").
  Copy the whole name (first and last name) as one item.
- student_numbers: a UW student number, a number of 7 digits, such as 1234567.
- phones: a phone number in any form, such as 555-0142, (206) 555-0142 or 206.555.0142.
- emails: an email address, such as sam.lee@example.com.
Not personal details (never put them in names):
- UW offices, websites and systems: MyUW, Register.UW, Canvas, Duo, UW NetID, Husky Card, MyISSS, FAFSA,
  I-20, F-1, Parchment, StarRez, Identity.UW, UW-IT, Office of the Registrar, Financial Aid, residence halls.
  Put these in uw_terms.
- words like I, me, my, someone, my roommate, my advisor, Hi, Thanks, months, days and places.
If there is nothing of a kind, give an empty list [] for it."""

examples = """Question: Hi, I am Mia Torres. My Husky Card stopped working. Call me at 555-0177 or write to mia.t@example.com.
Output: {"names": ["Mia Torres"], "student_numbers": [], "phones": ["555-0177"], "emails": ["mia.t@example.com"], "uw_terms": ["Husky Card"]}

Question: How do I add a class in Register.UW after the first week?
Output: {"names": [], "student_numbers": [], "phones": [], "emails": [], "uw_terms": ["Register.UW"]}

Question: My advisor Dev Patel said my Canvas grade is wrong. Student number 1987654. Regards, Kenji Mori
Output: {"names": ["Dev Patel", "Kenji Mori"], "student_numbers": ["1987654"], "phones": [], "emails": [], "uw_terms": ["Canvas"]}"""

output_format = """Return only JSON with exactly these five keys, each one a list of strings:
{"names": [...], "student_numbers": [...], "phones": [...], "emails": [...], "uw_terms": [...]}
Do not add explanations or any other text."""


def build_prompt(text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {text}
Output:</query>"""
    return prompt


def clean_word(word): #Removes punctuation from the start and end of a word.
    return word.strip(" ,;:!?.\"'()[]<>{}/#*")


def is_word_char(char): #True for an English letter or a digit. Chinese characters and punctuation are not word characters, so "联系maya@example.org" still has a boundary before "maya".
    return char.isascii() and char.isalnum()


def is_email_char(char): #True for a character that can be in an email address, such as letters, digits, ".", "_", "%", "+" and "-".
    return char.isascii() and (char.isalnum() or char in "._%+-")


def emails_in(word): #Finds every email address inside a word, even with no space around it: "请联系maya@example.org，学费" -> ["maya@example.org"].
    emails = []
    at = word.find("@")
    while at != -1:
        start = at
        while start > 0 and is_email_char(word[start - 1]):
            start = start - 1
        end = at + 1
        while end < len(word) and is_email_char(word[end]):
            end = end + 1
        email = word[start:end].strip(".")   # "maya@example.org." -> "maya@example.org"
        if "@" in email:
            name, domain = email.split("@", 1)
            if name != "" and "." in domain and not domain.endswith("."):
                emails.append(email)
        at = word.find("@", at + 1)
    return emails


def to_list(value): #Makes the LLM's value a list of strings: "a" -> ["a"], None -> [], [{"name": "a"}] -> ["a"].
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    items = []
    for item in value:
        if isinstance(item, str):
            items.append(item.strip())
        elif isinstance(item, dict):
            for part in item.values():
                if isinstance(part, str):
                    items.append(part.strip())
    return items


def ask_llm(text): #Asks the LLM to list the personal details. Asks again up to 3 times. Returns a dict of lists.
    prompt = build_prompt(text)
    tries = 0
    while tries < 3:
        tries = tries + 1
        output = ollama.generate(model="llama3.2", prompt=prompt, format="json", options={"num_predict": 500})
        answer = read_json(output.response)
        valid = True
        for key in PLACEHOLDERS:
            if key not in answer:
                valid = False
        if valid:
            lists = {}
            for key in PLACEHOLDERS:
                lists[key] = to_list(answer[key])
            lists["uw_terms"] = to_list(answer.get("uw_terms"))
            return lists
    raise ValueError("The LLM did not list the personal details in JSON after 3 tries.")


def is_uw_term(item, uw_terms): #True if the item is a UW term, a part of one ("Husky" in "Husky Card"), or has one in it("Jordan Example MyUW"). It compares whole words, so "Al" is not a part of "Financial Aid".
    low = " " + item.lower() + " "
    for term in uw_terms:
        term_low = " " + term.lower() + " "
        if low in term_low or term_low in low:
            return True
    return False


def strip_title(name): #Removes a title at the start of a name: "Prof. Ana Ruiz" -> "Ana Ruiz".
    words = name.split()
    while len(words) > 1 and clean_word(words[0]).lower() in TITLES:
        words = words[1:]
    return " ".join(words)


def phone_shape(item): #Writes a phone number with dashes only: "(206) 555-0142" -> "206-555-0142".
    item = item.replace("(", "").replace(")", "").strip()
    return item.replace(" ", "-").replace("--", "-")


def item_length(pair): #The length of the item in a pair [item, placeholder]. Used to sort the longest items first.
    return len(pair[0])


def is_phone(word): #True for 555-0142, 206-555-0142, 206.555.0142, +1-206-555-0142, 2065550142. False for 2027-2028 (years) and 2026-11-09 (a date).
    digits = ""
    for char in word:
        if char.isdigit():
            digits = digits + char
        elif char not in "-.+":
            return False
    if word.startswith("+") and 8 <= len(digits) <= 15: # an international number such as +8618612618898
        return True
    if "-" not in word and "." not in word:
        return len(digits) == 10 or (len(digits) == 11 and digits[0] == "1")
    groups = word.replace(".", "-").strip("+").split("-")
    if len(groups[-1]) != 4:
        return False
    for number in range(len(groups) - 1):
        group = groups[number]
        if len(group) == 3:
            continue
        if number == 0 and len(group) == 1: # a country code such as +1
            continue
        return False
    return 7 <= len(digits) <= 11


def find_with_code(text): #Finds emails, phone numbers and student numbers with code, word by word. Returns a dict with the same keys as PLACEHOLDERS.
    found = {"names": [], "student_numbers": [], "phones": [], "emails": []}
    words = text.split()
    for number in range(len(words)):
        word = clean_word(words[number])
        emails = emails_in(word)
        if len(emails) > 0:
            for email in emails:
                found["emails"].append(email)
        elif is_phone(word):
            # "(206) 555-0142": add the area code in brackets that comes before it.
            before = ""
            if number > 0:
                before = words[number - 1].strip(",;:")
            if len(before) == 5 and before[0] == "(" and before[4] == ")" and before[1:4].isdigit():
                found["phones"].append(before + " " + word)
            found["phones"].append(word)
        elif word.isdigit() and len(word) == 7: # a UW student number has exactly 7 digits
            found["student_numbers"].append(word)
        elif word.isdigit() and len(word) == 3 and number + 2 < len(words):
            # "206 555 0142": a phone number in three parts.
            middle = clean_word(words[number + 1])
            last = clean_word(words[number + 2])
            if middle.isdigit() and len(middle) == 3 and last.isdigit() and len(last) == 4:
                phone = word + " " + middle + " " + last
                if number > 0 and words[number - 1] in ["+1", "1"]:
                    found["phones"].append(words[number - 1] + " " + phone)
                found["phones"].append(phone)
    return found


def is_name_word(word): #True for a word that can be part of a name: Sam, O'Brien, Mary-Jane.
    if len(word) < 2 or not word[0].isupper():
        return False
    if word.upper() == word: # all capitals, such as FAFSA or ISS
        return False
    letters = word.replace("'", "").replace("-", "")
    if not letters.isalpha():
        return False
    return word.lower() not in COMMON_WORDS and word.lower() not in NOT_NAMES


def find_names_with_code(text): #A backup for the LLM: names after "my name is", "Thanks," ..., and two name words in a row.
    names = []
    low = text.lower()
    # (cue, how many name words it needs at least)
    cues = [("my name is ", 1), ("name: ", 1), ("name is ", 1), ("thanks, ", 1), ("thank you, ", 1),
            ("regards, ", 1), ("from: ", 1), ("sincerely, ", 1), ("cheers, ", 1), ("best, ", 1),
            ("signed, ", 1), ("i am ", 2), ("i'm ", 2), ("this is ", 2)]
    for cue, needed in cues:
        start = low.find(cue)
        while start != -1:
            after = text[start + len(cue):].split()
            name_words = []
            for word in after[:3]:
                clean = clean_word(word)
                if not is_name_word(clean):
                    break
                name_words.append(clean)
                if clean != word.strip("'\""):  # the word ended with , . ( ... so the name ends here
                    break
            if len(name_words) >= needed:
                names.append(" ".join(name_words))
            start = low.find(cue, start + 1)
    # Two name words in a row, such as "my advisor Priya Shah said".
    words = text.split()
    for word in words:
        word = clean_word(word)
        if word.endswith(("'s", "’s")) and is_name_word(word[:-2]):
            names.append(word[:-2])
    for number in range(len(words) - 1):
        first = words[number]
        second = clean_word(words[number + 1])
        if first != clean_word(first):  # "Hi, Canvas" -> the first word ends with a comma
            continue
        if is_name_word(first) and is_name_word(second):
            names.append(first + " " + second)
    return names


def should_hide(item, key, text, uw_terms): #True if the item is a real personal detail in the text that should be hidden.
    if len(item) < 2 or item not in text:
        return False
    if key == "emails":
        return emails_in(item) == [item]   # only the address itself, never the Chinese text around it
    if key == "student_numbers":
        return item.isdigit() and len(item) == 7
    if key == "phones":
        return is_phone(phone_shape(item))
    # key == "names"
    if item.lower() in NOT_NAMES or item.lower() in COMMON_WORDS:
        return False
    if not item[0].isupper() or "@" in item:
        return False
    for char in item:
        if char.isdigit():
            return False
    if item.upper() == item:   # all capitals: an acronym such as FAFSA
        return False
    if is_uw_term(item, uw_terms):
        return False
    # Every word of the name must look like a name word ("Mary-Jane", "O'Brien", "Lee").
    for word in item.split():
        if not is_name_word(clean_word(word)) and word.lower() not in ["de", "van", "von", "da", "del", "la"]:
            return False
    return True


def replace_item(text, item, placeholder): #Replaces each whole-word use of item with placeholder. "Sam" is replaced, "Samsung" is not. Returns the new text and how many times it replaced the item.
    count = 0
    start = text.find(item)
    while start != -1:
        end = start + len(item)
        before_ok = start == 0 or not is_word_char(text[start - 1])
        after_ok = end == len(text) or not is_word_char(text[end])
        if before_ok and after_ok:
            text = text[:start] + placeholder + text[end:]
            count = count + 1
            start = text.find(item, start + len(placeholder))
        else:
            start = text.find(item, start + 1)
    return text, count


def redact(text):
    # 1. The LLM lists the personal details (names are the part that needs language understanding).
    llm_lists = ask_llm(text)

    # 2. Code finds emails, phones and student numbers exactly, and is a backup for names.
    code_lists = find_with_code(text)
    code_lists["names"] = find_names_with_code(text)

    # UW terms that must stay: our list + the ones the LLM found (not the ones it also called a name).
    llm_terms = []
    for term in llm_lists["uw_terms"]:
        if term in text and term not in llm_lists["names"] and "@" not in term and not term.isdigit():
            llm_terms.append(term)

    # 3. Collect every item to hide, with its placeholder.
    to_hide = []  # a list of [item, placeholder]
    for key in ["emails", "phones", "student_numbers", "names"]:
        for item in llm_lists[key]:
            item = clean_word(item)
            if key == "names":
                item = strip_title(item)
            candidates = [item]
            if key == "emails":
                candidates = emails_in(item)   # the LLM may copy Chinese text next to the address
            for candidate in candidates:
                if should_hide(candidate, key, text, UW_TERMS + llm_terms):
                    to_hide.append([candidate, PLACEHOLDERS[key]])
        for item in code_lists[key]:
            if should_hide(item, key, text, UW_TERMS):
                to_hide.append([item, PLACEHOLDERS[key]])

    # 4. Replace the longest items first, so "Jordan Example" goes before "Jordan",
    #    and "(206) 555-0142" before "555-0142".
    to_hide.sort(key=item_length, reverse=True)
    redacted_text = text
    items_hidden = 0
    for item, placeholder in to_hide:
        redacted_text, count = replace_item(redacted_text, item, placeholder)
        items_hidden = items_hidden + count

    return {"redacted_text": redacted_text, "items_hidden": items_hidden}


if __name__ == "__main__":
    text = input("Text: ")
    result = redact(text)
    print(result)
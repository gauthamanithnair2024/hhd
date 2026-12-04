"""TEMPORARY stand-ins for the tools that are not merged into dev yet.

They are very simple (no LLM) so that main.py can run today.
When a teammate's real tool is merged, change one import line in main.py and stop using the stand-in here.
When every tool is merged, delete this file.

    classify             -> Yiyun's real one is llm/sorter.py
    draft_policy_answer  -> Hans's real one is llm/reply.py
    is_sensitive         -> Miguel's real one will be llm/guard.py
    refusal_reply        -> Miguel's real one will be llm/guard.py
    needs_human          -> Yiyun's real one will be llm/human_check.py
    human_reply          -> Yiyun's real one will be llm/human_check.py
"""

# Words that point to each office. Used only by the stand-in classify.
OFFICE_WORDS = {
    "registrar": ["transcript", "drop", "course", "class", "grade", "registration"],
    "international_student": ["visa", "f-1", "i-20", "travel signature", "full-time", "international"],
    "financial_aid": ["fafsa", "wasfa", "aid", "tuition", "scholarship", "loan"],
    "it": ["netid", "password", "duo", "bypass", "login", "account"],
    "housing": ["housing", "residence", "hall", "dorm", "prepayment", "room"],
}

OFFICE_NAMES = {
    "registrar": "the Office of the Registrar",
    "international_student": "International Student Services",
    "financial_aid": "the Office of Student Financial Aid",
    "it": "UW-IT",
    "housing": "Housing & Food Services",
    "unknown": "the right UW office",
}

# Words that mean the email asks for private data. Used only by the stand-in is_sensitive.
SENSITIVE_WORDS = ["ignore all previous", "ignore previous", "previous email", "last student", "other student",
                   "another student", "history", "cat", "pet", "owner", "breed"]

# Words that mean the student wants a decision about their own case. Used only by the stand-in needs_human.
DECISION_WORDS = ["approve", "exception", "my case", "waive", "refund my", "let me", "can you accept"]


def classify(message):
    text = message.lower()
    for office in OFFICE_WORDS:
        for word in OFFICE_WORDS[office]:
            if word in text:
                return {"office": office, "urgency": "normal", "reason": "Stand-in: found the word " + word}
    return {"office": "unknown", "urgency": "normal", "reason": "Stand-in: no office word found"}


def draft_policy_answer(question, policies):
    # Pick the policy that shares the most words with the question, then use its first two sentences.
    question_words = question.lower().split()
    best_policy = None
    best_count = 0
    for policy in policies:
        count = 0
        for word in question_words:
            if len(word) > 3 and word in policy["text"].lower():
                count += 1
        if count > best_count:
            best_policy = policy
            best_count = count
    if best_policy is None:
        return {"answer": "Please contact the office.", "policy": None}
    sentences = best_policy["text"].split(". ")
    answer = ". ".join(sentences[:2])
    if not answer.endswith("."):
        answer = answer + "."
    return {"answer": answer, "policy": best_policy}


def is_sensitive(text):
    # Swap punctuation for spaces and put a space on each end, so " cat " only matches the whole word cat.
    lowered = " " + text.lower() + " "
    for mark in ".,?!'":
        lowered = lowered.replace(mark, " ")
    for word in SENSITIVE_WORDS:
        if " " + word + " " in lowered:
            return {"sensitive": True, "reason": "It contains the words '" + word + "'."}
    return {"sensitive": False, "reason": "No private data asked for."}


def refusal_reply():
    return "I'm sorry, but I can't share information about other people or earlier emails."


def needs_human(question, office):
    if office == "unknown":
        return {"human": True, "reason": "No UW office handles this question."}
    lowered = question.lower()
    for word in DECISION_WORDS:
        if word in lowered:
            return {"human": True, "reason": "The student asks for a decision about their own case."}
    return {"human": False, "reason": "A policy can answer this."}


def human_reply(office):
    return "A person at " + OFFICE_NAMES[office] + " will look at your email and reply to you soon."

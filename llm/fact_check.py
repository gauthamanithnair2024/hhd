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
import ollama

# This lets the file work both as "python3 llm/fact_check.py" and as "from llm.fact_check import ...".
if __package__:
    from .utils import split_sentences, read_json
    from .model import MODEL
else:
    from utils import split_sentences, read_json
    from model import MODEL

STATUSES = ["supported", "unsupported"]

# Numbers written as words, and month names. If one is in the answer but not in the policy, it is made up.
NUMBER_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve", "once", "twice", "first", "second", "third",
                "january", "february", "march", "april", "june", "july", "august",
                "september", "october", "november", "december"]

# Small common words. They are skipped when we count which words of a sentence are in the policy.
COMMON_WORDS = ["a", "an", "the", "is", "are", "be", "to", "of", "for", "and", "or", "in", "on", "at",
                "by", "your", "you", "it", "its", "can", "must", "this", "that", "with", "from", "each",
                "any", "if", "who", "not", "no", "do", "does"]

# Words that can flip the meaning of a sentence. A sentence with one of these always goes to the LLM.
NEGATION_WORDS = ["no", "not", "never", "cannot", "can't", "don't", "doesn't", "won't", "isn't", "aren't",
                  "longer", "only", "without", "unless", "except"]

instruction = """You are a careful fact checker for the University of Washington help desk.
You get a policy and one sentence from a draft answer. Decide if the policy supports the sentence."""

context = """Use only the policy. Do not use anything else you know about UW.
A sentence is "supported" if the policy states the same fact, even in different words.
A sentence is "unsupported" if any part of it is not in the policy, or if it disagrees with the policy.
Look closely at every number, date, dollar amount, time limit and place. If one of them is different
from the policy, or the policy does not give it, the sentence is "unsupported".
A sentence that adds a promise, a rule, a fee, a refund or a step that the policy never mentions is "unsupported".
A sentence that says something is allowed when the policy says it is not allowed is "unsupported".
A sentence that gives only part of a policy sentence is still "supported" if that part is true.
For example, if the policy says "bring your Husky Card or a passport", the sentence "bring your Husky Card" is supported."""

examples = """Policy: The gym is open from 6 a.m. to 10 p.m. A day pass costs $8. Lockers must be emptied every night.
Sentence: You can use the gym from 6 a.m. until 10 p.m.
Output: {"status": "supported"}

Policy: The gym is open from 6 a.m. to 10 p.m. A day pass costs $8. Lockers must be emptied every night.
Sentence: A day pass costs $10.
Output: {"status": "unsupported"}

Policy: The gym is open from 6 a.m. to 10 p.m. A day pass costs $8. Lockers must be emptied every night.
Sentence: You can leave your things in a locker over the weekend.
Output: {"status": "unsupported"}

Policy: The gym is open from 6 a.m. to 10 p.m. A day pass costs $8. Lockers must be emptied every night.
Sentence: Students get a free day pass on their birthday.
Output: {"status": "unsupported"}"""

output_format = """Return only JSON with one key, status. The value must be "supported" or "unsupported".
Example: {"status": "supported"}"""


def build_prompt(sentence, policy_text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Policy: {policy_text}
Sentence: {sentence}
Output:</query>"""
    return prompt


def clean(text):
    # Make text easy to compare: small letters, no period at the end, no extra spaces.
    text = text.lower().strip()
    if text.endswith("."):
        text = text[:-1]
    return " ".join(text.split())


def find_numbers(text):
    # Make a list of every word in text that is a number or a month, such as "$13", "2027", "two" or "march".
    numbers = []
    for word in text.split():
        word = word.strip(".,;:!?()")
        has_digit = False
        for letter in word:
            if letter.isdigit():
                has_digit = True
        if has_digit or word.lower() in NUMBER_WORDS:
            numbers.append(word.lower())
    return numbers


def missing_share(sentence, policy_text):
    # Returns the share (0 to 1) of the sentence's important words that are not in the policy.
    policy_words = []
    for word in policy_text.lower().split():
        policy_words.append(word.strip(".,;:!?()"))
    important = 0
    missing = 0
    for word in sentence.lower().split():
        word = word.strip(".,;:!?()")
        if word == "" or word in COMMON_WORDS:
            continue
        important += 1
        if word not in policy_words:
            missing += 1
    if important == 0:
        return 0
    return missing / important


def has_negation(text):
    # True if the text has a word like "not" or "no longer", which can flip what a sentence means.
    for word in text.lower().split():
        if word.strip(".,;:!?()") in NEGATION_WORDS:
            return True
    return False


def inside_one_policy_sentence(sentence, policy_text):
    # True if every important word of the sentence is in ONE sentence of the policy,
    # and neither of them has a negation word. Then the sentence is a short version of that policy sentence.
    if has_negation(sentence):
        return False
    for policy_sentence in split_sentences(policy_text):
        if missing_share(sentence, policy_sentence) == 0 and not has_negation(policy_sentence):
            return True
    return False


def check_sentence(sentence, policy_text):
    # 1. A sentence copied word for word from the policy is supported. No LLM needed.
    if clean(sentence) in clean(policy_text):
        return "supported"

    # 2. A number, date or dollar amount that is not in the policy at all is made up. No LLM needed.
    policy_numbers = find_numbers(policy_text)
    for number in find_numbers(sentence):
        if number not in policy_numbers:
            return "unsupported"

    # 3. If more than half of the important words are not in the policy, the sentence talks
    #    about something the policy never says. No LLM needed.
    if missing_share(sentence, policy_text) > 0.5:
        return "unsupported"

    # 4. If every important word is in one policy sentence (and nothing says "not"), it is a short
    #    version of that sentence, like "Reset your password at Identity.UW". No LLM needed.
    if inside_one_policy_sentence(sentence, policy_text):
        return "supported"

    # 5. Otherwise ask the LLM. Try up to 3 times.
    prompt = build_prompt(sentence, policy_text)
    tries = 0
    while tries < 3:
        output = ollama.generate(model=MODEL, prompt=prompt, format="json",
                                 options={"num_predict": 500, "temperature": 0})
        answer = read_json(output.response)
        status = str(answer.get("status", "")).lower().strip()
        if status in STATUSES:
            return status
        tries += 1
    raise ValueError("The LLM did not give supported or unsupported after 3 tries.")


def check_answer(answer, policy_text):
    sentences = split_sentences(answer)
    checks = []
    overall = "supported"
    for sentence in sentences:
        status = check_sentence(sentence, policy_text)
        checks.append({"claim": sentence, "status": status})
        if status == "unsupported":
            overall = "needs_review"
    return {"status": overall, "checks": checks}


if __name__ == "__main__":
    answer = input("Answer: ")
    policy = "An official transcript costs $13 for each copy. Paper transcripts can no longer be picked up."
    print(check_answer(answer, policy))

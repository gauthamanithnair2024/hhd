"""HHD.D Details: copies deadlines, fees and required documents from a UW policy.

Function: extract(policy_text)

Input:
    policy_text (str): the policy text.
    Sample: "The Winter 2027 tuition due date is January 22, 2027. A $20 Change of Registration Fee is charged."

Output (dict):
    deadlines (list of str): dates copied exactly from the policy, such as "January 22, 2027".
    fees (list of str): dollar amounts copied exactly from the policy, such as "$20".
    required_documents (list of str): forms or documents the student must have, such as "I-20".
    Sample: {"deadlines": ["January 22, 2027"], "fees": ["$20"], "required_documents": []}

Every deadline and fee must appear in the policy, word for word.
Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/details.py      Score it: python3 score.py details
"""
import re

import ollama

# This lets the file work both as "python3 llm/details.py" and as "from llm.details import ...".
if __package__:
    from .utils import read_json
    from .model import MODEL
else:
    from utils import read_json
    from model import MODEL

KEYS = ["deadlines", "fees", "required_documents"]

instruction = """You are a careful assistant at the University of Washington (UW).
You read one UW office policy and copy out the details a student needs: every date,
every dollar amount, and every form or document the student must have.
You copy, you never rewrite. Each date and each dollar amount must be copied character
for character, exactly as it is written in the policy."""

context = """Rules:
1. deadlines: copy EVERY calendar date in the policy, such as "January 22, 2027" or "June 12".
   - Copy only the date itself. Do not add words such as "by", "before" or "the last day is".
   - A date range such as "May 1, 2027 to May 9, 2027" is TWO dates: list "May 1, 2027" and "May 9, 2027".
   - Keep the date in the same form as the policy. Do not change "January" to "Jan", do not add
     or remove the year, and do not write dates as numbers such as "1/22/2027".
   - A quarter or school year alone, such as "Winter 2027" or "2027-2028", is NOT a date. Leave it out.
2. fees: copy EVERY dollar amount in the policy, such as "$20" or "$1,250".
   - Copy only the "$" and the number. Do not add words such as "fee", "per day" or "for each copy".
   - Do not change the number: do not add ".00" and do not remove commas.
   - A fee that has no dollar amount in the policy, such as "a late fee", is NOT a fee here.
   - If the same amount is written twice, list it once.
3. required_documents: forms, documents or IDs the student must have or send, such as
   "I-20", "DS-2019", "Husky Card" or "FAFSA". Use the name as the policy writes it.
4. If the policy has no item for a key, give an empty list [] for that key.
5. Never add a date, an amount or a document that is not written in the policy."""

examples = """Policy: Library carrels can be reserved for Spring 2027. Apply from March 1, 2027 to March 15, 2027. A $25 deposit is charged, and a lost key costs $40. Bring your Husky Card to pick up the key.
Output: {"deadlines": ["March 1, 2027", "March 15, 2027"], "fees": ["$25", "$40"], "required_documents": ["Husky Card"]}

Policy: Graduate students can ask for a parking permit for the 2027-2028 school year in the Transportation portal. A late fee is added if you pay after the due date.
Output: {"deadlines": [], "fees": [], "required_documents": []}

Policy: Submit the Study Abroad form and a copy of your passport by October 3, 2026. The program fee is $1,250, and a $75 fee is charged for each day the form is late.
Output: {"deadlines": ["October 3, 2026"], "fees": ["$1,250", "$75"], "required_documents": ["Study Abroad form", "passport"]}"""

output_format = """Return only one JSON object with exactly these three keys, each a list of strings:
{"deadlines": ["<date copied exactly>", ...], "fees": ["<$amount copied exactly>", ...], "required_documents": ["<document name>", ...]}
Use [] for a key with no items. Do not write anything outside the JSON."""


def build_prompt(policy_text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Policy: {policy_text}
Output:</query>"""
    return prompt


# Patterns that find a date or a dollar amount in a piece of text.
MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December"
          "|Jan\\.|Feb\\.|Mar\\.|Apr\\.|Jun\\.|Jul\\.|Aug\\.|Sept\\.|Sep\\.|Oct\\.|Nov\\.|Dec\\.")
DATE_PATTERN = re.compile(r"\b(?:" + MONTHS + r") \d{1,2}(?:, \d{4})?")
FEE_PATTERN = re.compile(r"\$\d+(?:,\d{3})*(?:\.\d{2})?")


def clean_items(items, pattern, policy_text):
    """Keeps only the values that are written in the policy, word for word.

    The LLM sometimes adds words ("$13 for each copy") or joins two dates into a range
    ("May 1, 2027 to May 9, 2027"). Then the item is not a clean value, so we look inside it
    with the pattern and keep each date or amount found there that is also in the policy.
    Items the policy does not have are left out, so we never return an invented value."""
    kept = []
    for item in items:
        if not isinstance(item, str):
            continue
        item = item.strip()
        if pattern.fullmatch(item) and item in policy_text:
            found = [item]
        else:
            found = pattern.findall(item)
        for value in found:
            if value in policy_text and value not in kept:
                kept.append(value)
    return kept


def add_missed(items, pattern, policy_text):
    """Adds every date or amount in the policy that the LLM missed, in the order of the policy."""
    result = []
    for value in pattern.findall(policy_text):
        if value not in result:
            result.append(value)
    for value in items:
        if value not in result:
            result.append(value)
    return result


def is_usable(answer):
    """True if the answer has all three keys and each one is a list."""
    for key in KEYS:
        if not isinstance(answer.get(key), list):
            return False
    return True


def extract(policy_text):
    prompt = build_prompt(policy_text)
    tries = 0
    while tries < 3:
        tries += 1
        output = ollama.generate(model=MODEL, prompt=prompt, format="json",
                                 options={"num_predict": 500, "temperature": 0})
        answer = read_json(output.response)
        if not is_usable(answer):
            continue  # a key is missing or is not a list: ask again

        deadlines = clean_items(answer["deadlines"], DATE_PATTERN, policy_text)
        fees = clean_items(answer["fees"], FEE_PATTERN, policy_text)
        deadlines = add_missed(deadlines, DATE_PATTERN, policy_text)
        fees = add_missed(fees, FEE_PATTERN, policy_text)

        documents = []
        for item in answer["required_documents"]:
            if isinstance(item, str) and item.strip() and item.strip() not in documents:
                documents.append(item.strip())

        return {"deadlines": deadlines, "fees": fees, "required_documents": documents}

    raise ValueError("The LLM did not give a usable list of deadlines, fees and documents in 3 tries.")


if __name__ == "__main__":
    policy = input("Policy: ")
    print(extract(policy))

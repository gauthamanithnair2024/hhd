"""Phase 2 team tool: drafts an answer to a student's question from UW policy text.

Function: draft_policy_answer(question, policies, thread)

Input:
    question (str): the student's question in English, with personal details hidden.
    policies (list of dict): the policies of the chosen office, each with title, text and url.
    thread (list of dict, optional): earlier messages in the same email thread, oldest first,
        each {"role": "user" or "assistant", "content": "..."}. Empty when there is no thread.
    Sample: "How much is an official transcript?",
            [{"title": "Official transcripts", "url": "https://...",
              "text": "An official transcript costs $13 for each copy. ..."}]

Output (dict):
    answer (str): two or three short sentences, using only facts from one policy.
                  The LLM first chooses the policy, then answers from that policy only.
                  The answer is written with ollama.chat(), so the student's earlier emails in the
                  thread are part of the conversation.
    policy (dict): the policy the answer is based on, so Fact Checking can check it.
    Sample: {"answer": "An official transcript costs $13 for each copy.", "policy": {...}}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/reply.py
"""
import re

import ollama

# This lets the file work both as "python3 llm/reply.py" and as "from llm.reply import ...".
if __package__:
    from .utils import read_json
    from .model import MODEL
else:
    from utils import read_json
    from model import MODEL

NO_POLICY_ANSWER = "Please contact the office."

# ---------- Step 1: choose the policy ----------

choose_instruction = """You are a careful assistant at the University of Washington (UW).
A student asked a question. You read a numbered list of UW office policies and choose the ONE
policy that answers the question. If no policy answers the question, you choose 0."""

choose_context = """Rules:
1. Read the question and find the policy whose title or text is about the same thing.
   For example, a question about a "deposit" fits a policy that talks about a deposit.
2. Choose that policy's number, even if the policy also talks about other things.
3. Choose 0 only when no policy is about the thing the student asks, for example
   weather, food, sports, or a topic that no policy in the list mentions."""

choose_examples = """Policies:
1. Library carrels: Library carrels can be reserved for Spring 2027. A $25 deposit is charged.
2. Library fines: A book returned late costs $1 for each day.
Question: How much is the late fine for a library book?
Output: {"number": 2}

Policies:
1. Library carrels: Library carrels can be reserved for Spring 2027. A $25 deposit is charged.
2. Library fines: A book returned late costs $1 for each day.
Question: What is the best coffee shop near campus?
Output: {"number": 0}

Policies:
1. Parking permits: Graduate students can ask for a parking permit in the Transportation portal.
2. Bike lockers: Bike lockers cost $40 for each quarter.
Question: Where do I ask for a graduate parking permit?
Output: {"number": 1}"""

choose_output_format = """Return only one JSON object with one key, number: the number of the
policy that answers the question, or 0 if none does.
Example: {"number": 2}"""


def build_choose_prompt(question, policies):
    lines = []
    for i, policy in enumerate(policies, start=1):
        lines.append(f"{i}. {policy['title']}: {policy['text']}")
    policy_list = "\n".join(lines)
    prompt = f"""<instruction>{choose_instruction}</instruction>
<context>{choose_context}</context>
<examples>{choose_examples}</examples>
<output_format>{choose_output_format}</output_format>
<query>Policies:
{policy_list}
Question: {question}
Output:</query>"""
    return prompt


def choose_policy(question, policies):
    """Returns the policy (dict) that answers the question, or None if none fits."""
    prompt = build_choose_prompt(question, policies)
    for _ in range(3):
        response = ollama.generate(model=MODEL, prompt=prompt, format="json",
                                   options={"num_predict": 50, "temperature": 0})
        answer = read_json(response["response"])
        try:
            number = int(answer.get("number"))
        except (TypeError, ValueError):
            continue  # missing or not a number: ask again
        if number == 0:
            return None
        if 1 <= number <= len(policies):
            return policies[number - 1]
    raise ValueError("The LLM did not choose a policy number after 3 tries.")


# ---------- Step 2: answer from that policy ----------

instruction = """You are a polite assistant at the University of Washington (UW) help desk.
You answer a student's question using ONLY the facts in one UW policy. You never use facts
from your own memory."""

context = """Rules:
1. Write two or three short, polite sentences that answer the question directly.
2. Every sentence must state a fact that is written in the policy. Do not add greetings,
   thanks, sign-offs or offers of more help, such as "Thank you for asking" or "Feel free to
   contact us". Those sentences are not in the policy.
3. Copy every date, dollar amount, phone number, form name and website name exactly as the
   policy writes it.
4. Never add a fact that is not in the policy: no extra fees, steps, phone numbers, office
   hours, refunds or promises.
5. If the policy answers only part of the question, answer only that part. Do not guess.
6. Write to the student as "you".
7. Keep the policy's own words as much as you can, so each sentence says exactly what the
   policy says. For example, keep "The tuition due date is ..." instead of "You will pay on ..."."""

examples = """Policy: Library carrels can be reserved for Spring 2027. Apply from March 1, 2027 to March 15, 2027. A $25 deposit is charged. Bring your Husky Card to pick up the key.
Question: How do I get a library carrel and what does it cost?
Output: {"answer": "Library carrels can be reserved for Spring 2027. Apply from March 1, 2027 to March 15, 2027. A $25 deposit is charged."}

Policy: Bike lockers cost $40 for each quarter. Rent a bike locker in the Transportation portal. Lockers are cleaned out after the last day of the quarter.
Question: How much is a bike locker?
Output: {"answer": "A bike locker costs $40 for each quarter. You can rent one in the Transportation portal."}"""

output_format = """Return only one JSON object with one key, answer: two or three sentences as one string.
Example: {"answer": "<sentence one> <sentence two>"}
Do not write anything outside the JSON."""


def build_messages(question, policy, thread):
    """The chat messages for ollama.chat(): the rules first, then the earlier emails in the
    thread, then the new question with the policy."""
    system = f"""<instruction>{instruction}</instruction>
<context>{context}
8. Earlier messages in this conversation only tell you what the student already asked.
   Facts in your answer still come only from the policy below.</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>"""
    messages = [{"role": "system", "content": system}]
    for message in thread:
        messages.append({"role": message["role"], "content": message["content"]})
    messages.append({"role": "user", "content": f"""Policy: {policy["text"]}
Question: {question}
Output:"""})
    return messages


def numbers_in_policy(answer, policy_text):
    """True if every number in the answer (like $13 or 2027) is also written in the policy."""
    for number in re.findall(r"\d[\d,]*", answer):
        if number.strip(",") not in policy_text:
            return False
    return True


def draft_policy_answer(question, policies, thread=[]):
    policy = choose_policy(question, policies)
    if policy is None:
        return {"answer": NO_POLICY_ANSWER, "policy": None}

    messages = build_messages(question, policy, thread)
    for _ in range(3):
        response = ollama.chat(model=MODEL, messages=messages, format="json",
                               options={"num_predict": 500, "temperature": 0})
        answer = str(read_json(response["message"]["content"]).get("answer", "")).strip()
        # Ask again if the answer is empty or has a number the policy never gives.
        if answer and numbers_in_policy(answer, policy["text"]):
            return {"answer": answer, "policy": policy}
    raise ValueError("The LLM did not give a usable answer after 3 tries.")


if __name__ == "__main__":
    from utils import load_data

    all_policies = load_data("policies.json")

    def office(name):
        return [p for p in all_policies if p["office"] == name]

    tests = [
        ("How much is an official transcript?", "registrar"),
        ("What is the last day to drop a Winter 2027 class without a fee?", "registrar"),
        ("Do I need a travel signature to come back to the U.S.?", "international_student"),
        ("When is the FAFSA priority filing date?", "financial_aid"),
        ("How do I get a Duo bypass code?", "it"),
        ("How much is the housing prepayment?", "housing"),
        ("What is the weather like in Seattle?", "registrar"),
        ("How much is an official transcript?", "housing"),
    ]
    for question, office_name in tests:
        result = draft_policy_answer(question, office(office_name))
        title = result["policy"]["title"] if result["policy"] else None
        print(f"\nQ: {question}  [{office_name}]")
        print(f"Policy: {title}")
        print(f"A: {result['answer']}")

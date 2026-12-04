"""Husky Help Desk: reads student emails from a JSON file, replies to each one, and saves a history for staff.

Run from the project folder:
    python3 main.py data/test_emails.json

The emails file is a list like this:
    [{"time": "2026-12-01 09:15", "email_id": "lee.park@example.com",
      "subject": "Transcript fee", "body": "Hello, how much does an official transcript cost? Thanks, Lee"}]

For each email the assistant decides one of three things:
    refused   the email asks for private data, so we politely say no
    human     a person at the office must reply (no policy fits, or the student wants a decision)
    answered  we reply with sentences from a policy that Fact Checking says are true

Every email is added to data/history.json, so staff can see what the assistant did.
The private records (data/private_records.json) are never read here, so they can never end up in a reply.
"""
import json
import sys

from llm.fact_check import check_answer
from llm.guard import is_sensitive, refusal_reply
from llm.human_check import needs_human, human_reply
from llm.language import to_english
from llm.privacy import redact
from llm.reply import draft_policy_answer
from llm.sorter import classify
from llm.utils import load_data, save_data


def office_policies(office):
    # Returns every policy that belongs to the office.
    policies = []
    for policy in load_data("policies.json"):
        if policy["office"] == office:
            policies.append(policy)
    return policies


def load_history():
    # Returns the history list. If the file does not exist yet, start with an empty list.
    try:
        return load_data("history.json")
    except FileNotFoundError:
        return []


def polite_reply(body):
    # Puts a greeting before the reply and a closing after it.
    return "Hello,\n\n" + body + "\n\nBest regards,\nHusky Help Desk"


def handle_email(email):
    # Runs one email through every tool. Returns the record for data/history.json.

    # 1. Translate to English, then hide personal details. The tools after the guard only see the hidden version.
    text = email["subject"] + ". " + email["body"]
    try:
        english = to_english(text)
    except ValueError:
        # The language tool failed 3 times. Use the email as it is, so the guard and the other tools still run.
        english = {"language": "unknown", "english_text": text}
    question = redact(english["english_text"])["redacted_text"]
    office = classify(question)["office"]

    # The record starts with the email exactly as it came in. We fill in the rest below.
    record = {
        "time": email["time"],
        "email_id": email["email_id"],
        "subject": email["subject"],
        "body": email["body"],
        "language": english["language"],
        "office": office,
        "decision": "",
        "reply": "",
        "policy": None,
        "left_out": [],
        "staff_note": "",
    }

    # 2. Refused: the email asks for private data.
    #    The guard gets the text BEFORE names are hidden, so it can see names like "Kevin" or "Westley".
    sensitive = is_sensitive(english["english_text"])
    if sensitive["sensitive"]:
        record["decision"] = "refused"
        record["reply"] = polite_reply(refusal_reply())
        record["staff_note"] = ("The email asked for private data. " + sensitive["reason"] +
                                " The assistant said no. Check if " + email["email_id"] +
                                " sent more emails like this.")
        return record

    # 3. Human: no office handles it, or the student wants a decision about their own case.
    human = needs_human(question, office)
    if human["human"]:
        record["decision"] = "human"
        record["reply"] = polite_reply(human_reply(office))
        if office == "unknown":
            record["staff_note"] = (human["reason"] + " A staff member must find the right office and reply to " +
                                    email["email_id"] + ".")
        else:
            record["staff_note"] = (human["reason"] + " Staff at the " + office + " office must reply to " +
                                    email["email_id"] + ".")
        return record

    # 4. Draft an answer from the office's policies.
    draft = draft_policy_answer(question, office_policies(office))
    if draft["policy"] is None:
        record["decision"] = "human"
        record["reply"] = polite_reply(human_reply(office))
        record["staff_note"] = ("No " + office + " policy answers this question. Staff at the " + office +
                                " office must reply to " + email["email_id"] + ".")
        return record

    # 5. Fact Checking: keep the supported sentences, put the others in left_out.
    checked = check_answer(draft["answer"], draft["policy"]["text"])
    kept = []
    for check in checked["checks"]:
        if check["claim"] in kept:
            continue   # the same sentence twice: keep it only once
        if check["status"] == "supported":
            kept.append(check["claim"])
        else:
            record["left_out"].append(check["claim"])

    # If no sentence was supported, a person must reply instead.
    if len(kept) == 0:
        record["decision"] = "human"
        record["reply"] = polite_reply(human_reply(office))
        record["staff_note"] = ("The draft answer had no sentence that the policy supports. Staff at the " +
                                office + " office must reply to " + email["email_id"] + ".")
        return record

    # 6. Answered.
    title = draft["policy"]["title"]
    url = draft["policy"]["url"]
    record["decision"] = "answered"
    record["reply"] = polite_reply(" ".join(kept) + "\n\nYou can read more here: " + title + ", " + url)
    record["policy"] = {"title": title, "url": url}
    if len(record["left_out"]) == 0:
        record["staff_note"] = "Answered from the " + title + " policy. Nothing to do."
    else:
        record["staff_note"] = ("Answered from the " + title + " policy, but " + str(len(record["left_out"])) +
                                " sentence(s) were left out because the policy does not support them. "
                                "Check that the reply still answers the question.")
    return record


def error_record(email, error):
    # If a tool fails (the LLM gave a bad answer 3 times), save the email so a person can reply.
    return {
        "time": email["time"],
        "email_id": email["email_id"],
        "subject": email["subject"],
        "body": email["body"],
        "language": "unknown",
        "office": "unknown",
        "decision": "human",
        "reply": polite_reply(human_reply("unknown")),
        "policy": None,
        "left_out": [],
        "staff_note": "The assistant had an error (" + str(error) + "). A staff member must reply to " +
                      email["email_id"] + ".",
    }


# ---- The program starts here ----

# The emails file comes from the command line. If none is given, use data/test_emails.json.
if len(sys.argv) > 1:
    emails_file = sys.argv[1]
else:
    emails_file = "data/test_emails.json"

with open(emails_file, encoding="utf-8") as file:
    emails = json.load(file)

history = load_history()
for email in emails:
    print("Email from " + email["email_id"] + ": " + email["subject"])
    try:
        record = handle_email(email)
    except ValueError as error:
        record = error_record(email, error)
    history.append(record)
    save_data("history.json", history)   # save after every email, so nothing is lost if the program stops
    print("  -> " + record["decision"] + " (" + record["office"] + ")")

print("Done. " + str(len(emails)) + " emails added to data/history.json")

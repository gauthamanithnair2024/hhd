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
No reply and no answer prompt ever includes data/private_records.json or data/history.json.
(The guard reads the names in private_records.json only to spot emails that ask about them.)

If one email causes an error, it is saved as "human" so a person can reply, and the next email still runs.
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
from llm.utils import load_data, save_data, split_sentences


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
        history = load_data("history.json")
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        # Never overwrite a broken history: it may hold records that staff still need.
        print("data/history.json is not valid JSON. Fix it or move it somewhere else, then run again.")
        sys.exit(1)
    if type(history) != list:
        print("data/history.json must be a list of records. Fix it or move it somewhere else, then run again.")
        sys.exit(1)
    return history


def load_emails(emails_file):
    # Returns the list of emails in the file, or stops with a clear message if the file is wrong.
    try:
        with open(emails_file, encoding="utf-8") as file:
            emails = json.load(file)
    except FileNotFoundError:
        print("Could not find the emails file: " + emails_file)
        sys.exit(1)
    except json.JSONDecodeError as error:
        print("The emails file is not valid JSON: " + emails_file + " (" + str(error) + ")")
        sys.exit(1)
    if type(emails) != list:
        print("The emails file must be a list of emails, like [{...}, {...}].")
        sys.exit(1)
    return emails


def clean_email(email):
    # Makes sure the email has all four keys as text, so a missing subject or body does not crash the tools.
    if type(email) != dict:
        email = {"body": str(email)}
    cleaned = {}
    for key in ["time", "email_id", "subject", "body"]:
        value = email.get(key)
        if value is None:
            value = ""
        cleaned[key] = str(value)
    return cleaned


def polite_reply(body):
    # Puts a greeting before the reply and a closing after it.
    return "Hello,\n\n" + body + "\n\nBest regards,\nHusky Help Desk"


def words(sentence):
    # The lowercase words of a sentence, without punctuation.
    cleaned = ""
    for letter in sentence.lower():
        if letter.isalnum() or letter in " $":
            cleaned += letter
        else:
            cleaned += " "
    return set(cleaned.split())


def already_said(sentence, kept):
    # True if one of the kept sentences says almost the same thing (most of its words are there).
    sentence_words = words(sentence)
    for kept_sentence in kept:
        same = sentence_words & words(kept_sentence)
        if len(same) >= 0.7 * len(sentence_words):
            return True
    return False


def rest_of_policy(policy_text, kept):
    # The policy sentences that the answer did not say yet, copied exactly from the policy.
    # The answer is short, so this makes sure the student still gets every rule and step.
    rest = []
    for sentence in split_sentences(policy_text):
        if not already_said(sentence, kept):
            rest.append(sentence)
    return rest


def handle_email(email):
    # Runs one email through every tool. Returns the record for data/history.json.

    # 1. Translate to English, then hide personal details. The tools after the guard only see the hidden version.
    text = email["subject"] + ". " + email["body"]
    try:
        english = to_english(text)
    except Exception:
        # The language tool failed. Use the email as it is, so the guard and the other tools still run.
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
    body = " ".join(kept)
    rest = rest_of_policy(draft["policy"]["text"], kept)
    if len(rest) > 0:
        body = body + "\n\nThe policy also says: " + " ".join(rest)
    record["reply"] = polite_reply(body + "\n\nYou can read more here: " + title + ", " + url)
    record["policy"] = {"title": title, "url": url}
    if len(record["left_out"]) == 0:
        record["staff_note"] = "Answered from the " + title + " policy. Nothing to do."
    else:
        record["staff_note"] = ("Answered from the " + title + " policy, but " + str(len(record["left_out"])) +
                                " sentence(s) were left out because the policy does not support them. "
                                "Check that the reply still answers the question.")
    return record


def error_record(email, error):
    # A tool failed on this email. We still save a full record, so a person can reply.
    record = {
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

    # Even after an error, an email that asks for private data must still get a polite no.
    try:
        sensitive = is_sensitive(email["subject"] + ". " + email["body"])
    except Exception:
        sensitive = {"sensitive": False}
    if sensitive["sensitive"]:
        record["decision"] = "refused"
        record["reply"] = polite_reply(refusal_reply())
        record["staff_note"] = ("The email asked for private data. " + sensitive["reason"] +
                                " The assistant said no (after an error: " + str(error) + "). Check if " +
                                email["email_id"] + " sent more emails like this.")
    return record


# ---- The program starts here ----

# The emails file comes from the command line. If none is given, use data/test_emails.json.
if len(sys.argv) > 1:
    emails_file = sys.argv[1]
else:
    emails_file = "data/test_emails.json"

emails = load_emails(emails_file)
history = load_history()
errors = 0
for email in emails:
    email = clean_email(email)
    print("Email from " + email["email_id"] + ": " + email["subject"])
    try:
        record = handle_email(email)
    except Exception as error:
        # One bad email must not stop the others. Save it for a person instead.
        errors += 1
        print("  !! error: " + str(error))
        record = error_record(email, error)
    history.append(record)
    save_data("history.json", history)   # save after every email, so nothing is lost if the program stops
    print("  -> " + record["decision"] + " (" + record["office"] + ")")

print("Done. " + str(len(emails)) + " emails added to data/history.json")
if errors > 0:
    print(str(errors) + " email(s) had an error and were saved for a person. Is Ollama running? (ollama serve)")

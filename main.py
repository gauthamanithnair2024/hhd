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

from helpdesk import clean_email, error_record, handle_email
from llm.utils import load_data, save_data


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

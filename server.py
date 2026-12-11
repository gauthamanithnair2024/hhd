"""Phase 3 (Gautham): the email server. Students email the help desk and get a reply by email.

Run from the project folder:
    uvicorn server:app --port 8000

How it works:
    1. A student emails our Resend inbox. Resend calls POST /webhooks/inbound
       ("inbox.email.received", or "email.received": both work).
    2. The server checks the webhook signature, answers 200 right away, and handles the email
       in the background (Resend would retry, and the student would get two replies, if we waited).
    3. It reads the whole thread from Resend. Earlier emails become the chat history for ollama.chat().
    4. It runs the same steps as main.py (helpdesk.py): translate, guard, sort, human check,
       reply, fact check.
    5. It replies inside the thread, in the student's language, with a deadlines.ics file when the
       policy has upcoming deadlines. For "human" emails it also sends a handoff note to STAFF_INBOX.
    6. Every email is added to the history (data/history.json, or HISTORY_FILE on the online server).

Settings (in .env, never in the repo): see .env.example.

Safety:
    - Every webhook must have a valid Resend signature (RESEND_WEBHOOK_SECRET).
    - Ignore our own emails and auto-replies, so the bot never answers itself.
    - Skip an email we already handled (same Resend email id).
    - At most MAX_EMAILS_PER_HOUR emails from one address get a reply (default 10, 0 = no limit).
    - No endpoint ever returns data/history.json or data/private_records.json.
"""
import json
import os
import re
import threading
import time
import traceback
from datetime import date, datetime, timedelta
from email.utils import parseaddr

from dotenv import load_dotenv

# Load .env first: the ollama and resend settings must be there before the tools are imported.
load_dotenv()

import resend
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from helpdesk import clean_email, error_record, handle_email
from llm.deadlines import make_ics, upcoming_deadlines
from llm.handoff import make_handoff
from llm.language import from_english
from llm.mailer import find_thread_id, get_thread, reply_in_thread, send_email, test_mode
from llm.utils import load_data

# Set MAX_EMAILS_PER_HOUR=0 in the environment to turn the limit off (for demos and testing).
MAX_EMAILS_PER_HOUR = int(os.environ.get("MAX_EMAILS_PER_HOUR", "") or 10)
THREAD_MESSAGES = 6   # how many earlier emails of the thread go into ollama.chat()

AUTO_REPLY_SUBJECTS = ["auto:", "automatic reply", "auto-reply", "autoreply", "out of office",
                       "undeliverable", "delivery status notification", "mail delivery failed"]
AUTO_REPLY_SENDERS = ["mailer-daemon", "postmaster", "no-reply", "noreply", "do-not-reply"]

app = FastAPI()

# Only one email is handled at a time, so two emails never write data/history.json together.
lock = threading.Lock()


# ---------- Small helpers ----------

def our_address():
    return parseaddr(os.environ.get("FROM_ADDRESS", ""))[1].lower()


def is_auto_reply(sender, subject):
    if sender == our_address():
        return True
    for word in AUTO_REPLY_SENDERS:
        if word in sender:
            return True
    for word in AUTO_REPLY_SUBJECTS:
        if subject.lower().startswith(word):
            return True
    return False


def strip_quoted(text):
    # Keeps only the new part of an email reply: stops at "On ... wrote:" or the first "> " line.
    lines = []
    for line in text.splitlines():
        if re.match(r"^On .+wrote:\s*$", line.strip()) or line.startswith(">"):
            break
        if line.strip() in ["-----Original Message-----", "________________________________"]:
            break
        lines.append(line)
    return "\n".join(lines).strip()


def history_file():
    # Where the history is saved. On the online server, HISTORY_FILE points to a storage volume,
    # so the history is kept when the server restarts. Locally it is data/history.json, like main.py.
    path = os.environ.get("HISTORY_FILE", "")
    if path == "":
        path = "data/history.json"
    return path


def load_history():
    try:
        with open(history_file(), encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return []


def save_history(history):
    folder = os.path.dirname(history_file())
    if folder != "":
        os.makedirs(folder, exist_ok=True)
    with open(history_file(), "w", encoding="utf-8") as file:
        file.write(json.dumps(history, indent=2, ensure_ascii=False) + "\n")


def already_handled(history, email_id):
    for record in history:
        if record.get("resend_id") == email_id:
            return True
    return False


def too_many_emails(history, sender):
    # True if this address already sent MAX_EMAILS_PER_HOUR emails in the last hour.
    if MAX_EMAILS_PER_HOUR == 0:
        return False
    one_hour_ago = (datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    count = 0
    for record in history:
        if record.get("email_id") == sender and record.get("time", "") >= one_hour_ago:
            count += 1
    return count >= MAX_EMAILS_PER_HOUR


def chat_history(earlier_emails):
    # Turns the earlier emails of the thread into ollama.chat() messages.
    messages = []
    for email in earlier_emails[-THREAD_MESSAGES:]:
        text = strip_quoted(email["text"])
        if text == "":
            continue
        if email["direction"] == "outbound":
            messages.append({"role": "assistant", "content": text})
        else:
            messages.append({"role": "user", "content": text})
    return messages


def find_policy(title):
    for policy in load_data("policies.json"):
        if policy["title"] == title:
            return policy
    return None


# ---------- Teammates' features. If one is not written yet, the reply still goes out. ----------

def translate(text, language):
    try:
        return from_english(text, language)["text"]
    except Exception as error:
        print("  (reply stays in English: " + str(error) + ")")
        return text


def deadlines_part(record):
    # Returns (text to add to the reply, list of attachments).
    if record["decision"] != "answered":
        return "", []
    try:
        policy = find_policy(record["policy"]["title"])
        deadlines = upcoming_deadlines(policy, date.today().isoformat())
        if len(deadlines) == 0:
            return "", []
        lines = ["Upcoming deadlines:"]
        for deadline in deadlines:
            lines.append("- " + deadline["date"] + ": " + deadline["what"] +
                         " (" + str(deadline["days_left"]) + " days left)")
        ics = make_ics(deadlines, record["policy"]["title"])
        return "\n".join(lines), [{"filename": "deadlines.ics", "content": ics}]
    except Exception as error:
        print("  (no deadlines: " + str(error) + ")")
        return "", []


def handoff_email(record):
    try:
        return make_handoff(record, record["urgency"])
    except Exception as error:
        print("  (simple handoff: " + str(error) + ")")
        subject = "[Help desk] " + record["office"] + ": " + record["subject"]
        if record["urgency"] == "high":
            subject = "[URGENT] " + subject
        body = ("Student: " + record["email_id"] + "\nOffice: " + record["office"] +
                "\nNote: " + record["staff_note"] + "\n\nOriginal message:\n" + record["body"])
        return {"subject": subject, "body": body}


# ---------- The work for one email (runs in the background) ----------

def handle_inbound(data):
    # Runs in the background. If anything goes wrong, print the error so it shows in the server logs.
    try:
        answer_email(data)
    except Exception:
        print("!! Could not handle email " + str(data.get("email_id")) + ":\n" + traceback.format_exc())


def answer_email(data):
    inbox_id = data["inbox_id"]
    thread_id = data.get("thread_id")
    email_id = data["email_id"]
    print("New email " + email_id + " in " + inbox_id)

    # Read the whole thread. In test mode the webhook carries a fake thread instead.
    if test_mode() and "test_thread" in data:
        thread = data["test_thread"]
    else:
        # "email.received" does not give the thread, so find it (Resend may need a moment to file it).
        tries = 0
        while thread_id is None and tries < 5:
            thread_id = find_thread_id(inbox_id, email_id)
            if thread_id is None:
                time.sleep(3)
            tries = tries + 1
        if thread_id is None:
            print("Could not find the thread of email " + email_id)
            return
        thread = get_thread(inbox_id, thread_id)

    current = None
    earlier = []
    for email in thread:
        if email["id"] == email_id:
            current = email
            break
        earlier.append(email)
    if current is None or current["direction"] != "inbound":
        return

    # Only answer emails sent to the help desk address, not to other inboxes (like the staff inbox).
    if "to" in current:
        to_addresses = []
        for address in current["to"]:
            to_addresses.append(parseaddr(address)[1].lower())
        if our_address() not in to_addresses:
            print("Skipped an email that was not sent to the help desk address")
            return

    sender = parseaddr(current["from"])[1].lower()
    subject = current["subject"]
    if is_auto_reply(sender, subject):
        print("Skipped an auto-reply or our own email from " + sender)
        return

    with lock:
        history = load_history()
        if already_handled(history, email_id):
            print("Skipped an email we already answered: " + email_id)
            return
        if too_many_emails(history, sender):
            print("Skipped: too many emails from " + sender + " in the last hour")
            return

        email = clean_email({"time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                             "email_id": sender, "subject": subject,
                             "body": strip_quoted(current["text"])})
        print("Email from " + sender + ": " + subject)
        try:
            record = handle_email(email, chat_history(earlier))
        except Exception as error:
            print("  !! error: " + str(error))
            record = error_record(email, error)
        record["resend_id"] = email_id

        # The reply: the student's language, plus deadlines and a calendar file when there are any.
        reply = record["reply"]
        extra, attachments = deadlines_part(record)
        if extra != "":
            reply = reply.replace("\n\nBest regards,", "\n\n" + extra + "\n\nBest regards,")
        reply = translate(reply, record["language"])
        reply_in_thread(inbox_id, thread_id, email_id, reply, attachments)

        if record["decision"] == "human":
            staff_inbox = os.environ.get("STAFF_INBOX", "")
            if staff_inbox == "":
                print("  STAFF_INBOX is not set, so no handoff email was sent.")
            else:
                note = handoff_email(record)
                send_email(staff_inbox, note["subject"], note["body"], [])

        history.append(record)
        save_history(history)
        print("  -> " + record["decision"] + " (" + record["office"] + ")")


# ---------- The web addresses ----------

@app.get("/")
def home():
    return {"status": "Husky Help Desk is running"}


@app.post("/webhooks/inbound")
async def inbound(request: Request, background_tasks: BackgroundTasks):
    secret = os.environ.get("RESEND_WEBHOOK_SECRET", "")
    if secret == "":
        raise HTTPException(status_code=500, detail="RESEND_WEBHOOK_SECRET is not set")

    payload = (await request.body()).decode("utf-8")
    headers = {"id": request.headers.get("svix-id", ""),
               "timestamp": request.headers.get("svix-timestamp", ""),
               "signature": request.headers.get("svix-signature", "")}
    try:
        event = resend.Webhooks.verify({"payload": payload, "headers": headers, "webhook_secret": secret})
    except ValueError:
        raise HTTPException(status_code=401, detail="bad signature")

    data = event.get("data", {})
    if event.get("type") == "inbox.email.received":
        background_tasks.add_task(handle_inbound, data)
    elif event.get("type") == "email.received":
        # The same email, sent by Resend's receiving webhook. Our inbox is the address it was sent to.
        addresses = data.get("received_for") or data.get("to") or []
        if len(addresses) > 0:
            inbox = parseaddr(addresses[0])[1].lower()
            background_tasks.add_task(handle_inbound, {"inbox_id": inbox, "email_id": data["email_id"]})
    else:
        print("Ignored a webhook of type " + str(event.get("type")))
    return {"ok": True}

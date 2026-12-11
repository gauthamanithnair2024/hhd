"""Phase 3 (Gautham): every email step goes through Resend (https://resend.com).

Our help desk address is an Inbox in Resend. Resend groups the emails of one conversation into a
thread, so we can read the whole thread and reply inside it.

Functions:
    get_thread(inbox_id, thread_id)  returns every email in the thread, oldest first:
                                     [{"id", "from", "to", "subject", "direction", "text"}, ...]
                                     direction is "inbound" (from the student) or "outbound" (from us)
    find_thread_id(inbox_id, email_id)
                                     the id of the thread that holds this email, or None
    reply_in_thread(inbox_id, thread_id, email_id, text, attachments)
                                     replies to the student inside the thread, returns the Resend id
    send_email(to, subject, text, attachments)
                                     sends a new email (used for the staff handoff), returns the Resend id

attachments is a list like [{"filename": "deadlines.ics", "content": "BEGIN:VCALENDAR..."}].

Settings (in .env, never in the repo): RESEND_API_KEY, FROM_ADDRESS.
When MAIL_TEST_MODE=1, nothing is sent: emails are printed instead.
"""
import os
import re

import resend


def test_mode():
    return os.environ.get("MAIL_TEST_MODE", "") == "1"


def use_key():
    # Reads the key every time, so it always matches .env.
    key = os.environ.get("RESEND_API_KEY", "")
    if key == "":
        raise ValueError("RESEND_API_KEY is not set. Add it to .env (see .env.example).")
    resend.api_key = key


def html_to_text(html):
    # Some emails have only HTML. Remove the tags to get plain text.
    text = re.sub(r"<br\s*/?>|</p>|</div>", "\n", html)
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


def email_text(email):
    # The plain-text body of an email from Resend, or the HTML without tags.
    if email.get("text"):
        return email["text"]
    if email.get("html"):
        return html_to_text(email["html"])
    return ""


def make_attachments(attachments):
    # Resend wants the file content as a list of bytes (numbers 0-255).
    files = []
    for attachment in attachments:
        files.append({"filename": attachment["filename"],
                      "content": list(attachment["content"].encode("utf-8"))})
    return files


def get_thread(inbox_id, thread_id):
    use_key()
    page = resend.Inboxes.Threads.Emails.list(inbox_id, thread_id, {"limit": 20})
    emails = []
    for email in page.get("data", []):
        emails.append({"id": email["id"],
                       "from": email.get("from", ""),
                       "to": email.get("to") or [],
                       "subject": email.get("subject") or "",
                       "direction": email.get("direction", "inbound"),
                       "text": email_text(email)})
    return emails


def find_thread_id(inbox_id, email_id):
    # The "email.received" webhook does not say which thread the email is in,
    # so look through the newest threads of the inbox for this email.
    use_key()
    threads = resend.Inboxes.Threads.list(inbox_id).get("data", [])
    for thread in threads[:10]:
        for email in get_thread(inbox_id, thread["id"]):
            if email["id"] == email_id:
                return thread["id"]
    return None


def reply_in_thread(inbox_id, thread_id, email_id, text, attachments):
    if test_mode():
        print("---- TEST MODE: reply in thread " + thread_id + " ----")
        print(text)
        for attachment in attachments:
            print("[attached: " + attachment["filename"] + "]")
        return "test"
    use_key()
    params = {"inbox_id": inbox_id, "thread_id": thread_id, "email_id": email_id, "text": text}
    if len(attachments) > 0:
        params["attachments"] = make_attachments(attachments)
    result = resend.Inboxes.Threads.Emails.reply(params)
    return result.get("id", "")


def send_email(to, subject, text, attachments):
    if test_mode():
        print("---- TEST MODE: email to " + to + " ----")
        print("Subject: " + subject)
        print(text)
        return "test"
    use_key()
    params = {"from": os.environ.get("FROM_ADDRESS", ""), "to": [to], "subject": subject, "text": text}
    if len(attachments) > 0:
        params["attachments"] = make_attachments(attachments)
    result = resend.Emails.send(params)
    return result.get("id", "")

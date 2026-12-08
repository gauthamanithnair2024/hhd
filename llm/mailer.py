"""Phase 3 (Gautham): sends emails with Resend.

Function: send_email(to, subject, text, attachments)

Input:
    to (str): one email address.
    subject (str): the subject line.
    text (str): the plain-text body.
    attachments (list of dict): files to attach, each {"filename": "deadlines.ics", "content": "..."}.

Output (str): the Resend id of the sent email.

Settings (in .env): RESEND_API_KEY, FROM_ADDRESS.
When MAIL_TEST_MODE=1, nothing is sent: the email is printed instead. Use this for tests.
"""


def send_email(to, subject, text, attachments):
    # TODO (Gautham): send with Resend, or print it when MAIL_TEST_MODE=1.
    raise NotImplementedError("send_email is not written yet")

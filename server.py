"""Phase 3 (Gautham): the email server. Students email the help desk and get a reply by email.

Run from the project folder:
    uvicorn server:app --port 8000

How it works:
    1. Resend receives a student's email and calls POST /webhooks/inbound.
    2. The server checks the webhook signature, answers 200 right away, and handles the email
       in the background (Resend would retry, and send a second reply, if we waited).
    3. It runs the same steps as main.py: translate, guard, sort, human check, reply, fact check.
       The reply to the student is written with ollama.chat(), with earlier emails in the same
       thread as the chat history.
    4. answered / refused: reply to the student (in their language, with a .ics file if the
       policy has upcoming deadlines).
       human: reply "a person will help" to the student, and send a handoff email to STAFF_INBOX.
    5. Every email is added to data/history.json, like main.py.

Settings (in .env, never in the repo): see .env.example.

Safety:
    - Ignore emails from our own address and auto-replies, so the bot never answers itself.
    - Skip an email we already handled (same Resend email id).
    - No endpoint ever returns data/history.json or data/private_records.json.
"""

# TODO (Gautham): FastAPI app, Resend webhook, thread memory, ollama.chat() reply.

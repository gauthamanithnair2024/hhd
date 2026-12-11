# Gautham: email server, Resend, Ollama Cloud, thread memory, demo video

Files: `server.py`, `llm/mailer.py`, `main.py`, `llm/reply.py`, `requirements.txt`.

- [ ] Move the per-email steps out of `main.py` so both `main.py` and `server.py` can use them
- [ ] `llm/mailer.py`: send with Resend, print instead when `MAIL_TEST_MODE=1`
- [ ] `server.py`: FastAPI, `POST /webhooks/inbound` from Resend, signature check, background work, skip duplicates and auto-replies
- [ ] Thread memory: earlier emails in the same thread go into `ollama.chat()` as messages
- [ ] Student reply written with `ollama.chat()` (rubric point)
- [ ] Call the teammates' functions: `from_english`, `upcoming_deadlines` + `make_ics`, `make_handoff`
- [ ] Ollama Cloud on the hosted server (`OLLAMA_HOST`, `OLLAMA_API_KEY`, `OLLAMA_MODEL`), local `llama3.2` otherwise
- [ ] Add `fastapi`, `uvicorn` and `resend` to `requirements.txt`
- [ ] Phase 2 check: `python3 main.py data/test_emails.json` still gives 7 answered, 2 human, 1 refused
- [ ] Demo video (5 min max, scripted browser walkthrough, no code on screen)

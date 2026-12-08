# Phase 3 team plan

Branch: `phase-3-email-assistant`. Due Fri Dec 11, 11pm.

Students email the Husky Help Desk and get a reply by email. A FastAPI server receives each email
through Resend, runs our Phase 2 pipeline, and replies. If a person must reply, it sends a handoff
note to our staff test inbox. `python3 main.py emails.json` keeps working as before.

| Who | Feature | Edit these files | Your folder |
|---|---|---|---|
| Gautham | Email server, Resend, Ollama Cloud, thread memory, `ollama.chat()` reply, demo video | `server.py`, `llm/mailer.py`, `main.py`, `llm/reply.py` | `team/gautham/` |
| Weiwei | Reply in the student's language | `llm/language.py` (`from_english`) | `team/weiwei/` |
| Hans | Upcoming deadlines and a `.ics` calendar file | `llm/deadlines.py` | `team/hans/` |
| Miguel | Staff report and guard rules for email tricks | `staff.py`, `llm/guard.py` | `team/miguel/` |
| Yiyun | Handoff note for "human" emails | `llm/handoff.py` | `team/yiyun/` |

Your folder has `TASK.md` (what to build) and `cases.json` (your test cases: two examples are
there, please add about 20 in the same format). The rubric needs more than 95% reliability.

## How to work

```bash
git fetch origin
git checkout -b phase3-yourname origin/phase-3-email-assistant
# edit only your files, run your tests, then:
git add <your files>
git commit -m "what you did"
git push origin phase3-yourname
```

When your feature passes your test cases, merge it into `phase-3-email-assistant`
(or tell Gautham and he will merge it).

## Rules

- Edit only your own files, so nobody gets merge conflicts.
- Your function must follow the contract at the top of your file: same name, inputs and outputs.
  The server calls it exactly like that.
- Use local Ollama (`llama3.2`) while you work. You do not need a cloud key.
- Handoff emails go only to our own test inbox, never to a real UW office.
- No API keys in the repo. They go in `.env` (see `.env.example`).

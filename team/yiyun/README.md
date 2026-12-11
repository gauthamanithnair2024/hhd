# Yiyun — Phase 3 handoff notes

`make_handoff(record, urgency)` now creates the staff note expected by the server.
The subject contains the office and topic; only Sorter urgency `high` adds
`[URGENT] ` and priority `urgent`. The body contains the student's address,
office, urgency, one-sentence summary, staff note, and unchanged original message.

The summary uses `ollama.generate()` with the project's `MODEL` setting (local
`llama3.2` by default). Only the current email's subject and body are sent to the
model. No history or private-record files are read. Invalid, empty, overlong,
multi-sentence, or failed model responses fall back to the email subject.
The function returns text only; the existing server controls sending to STAFF_INBOX.

## Validation

From the repository root, after installing the project's dependencies:

```bash
python3 -m unittest discover -s team/yiyun -v
python3 team/yiyun/test_handoff.py --live
python3 llm/handoff.py
```

- 20 JSON cases: all five offices and unknown, each with high/normal/low urgency,
  plus the two supplied examples.
- 9 unittest methods passed, including the full 20-case matrix with mocked success
  and failure, 10 invalid model outputs, missing inputs, header newline handling,
  model object/dict response formats, current-record isolation, and no input mutation.
- Local llama3.2 live run: 20/20 contract checks passed; 20 generated summaries,
  zero fallbacks. The summaries were also read for relevance.
- These finite checks do not establish a production reliability percentage.
  LLM summaries can still omit detail or phrase requests imperfectly; staff should
  use the preserved original message and Sorter urgency for decisions.
- No email was sent. Full Resend/server integration and other teammates' features
  were outside this feature's validation.

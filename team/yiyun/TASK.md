# Yiyun: handoff note for "human" emails

Write `make_handoff(record, urgency)` in `llm/handoff.py`. The full contract is at the top of the file.

When a person must reply, the server emails this note to our staff test inbox, and the student
gets "a person will help you". Urgency comes from your Sorter's `classify()` (high, normal or low).

Checklist:
- [ ] Subject starts with "[URGENT] " only when urgency is high
- [ ] Body has the student's email, the office, a one-sentence summary, the staff_note and the original message
- [ ] Summary from `ollama.generate()`, falling back to the subject if the LLM fails (never raise an error)
- [ ] Nothing from `data/private_records.json` or other students' emails
- [ ] About 20 cases in `team/yiyun/cases.json` (all five offices, unknown, and each urgency)

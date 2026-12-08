# Hans: upcoming deadlines and a calendar file

Write `upcoming_deadlines(policy, today)` and `make_ics(deadlines, title)` in `llm/deadlines.py`.
The full contract is at the top of the file.

The server adds a short "Upcoming deadlines" list to the reply and attaches `deadlines.ics`,
so the student can add the dates to Google or Apple Calendar in one click.

Checklist:
- [ ] Dates found and read with code (a regex like "January 22, 2027"), not the LLM
- [ ] Only dates on or after `today`, sorted, with the right `days_left`
- [ ] A range like "January 19, 2027 to March 12, 2027" gives two deadlines
- [ ] `make_ics` returns a valid calendar that opens in Google Calendar or Apple Calendar
- [ ] About 20 cases in `team/hans/cases.json` (use the dated policies in `data/policies.json` and different `today` values)

"""Phase 3 (Miguel): a to-do list for help desk staff, made from data/history.json.

Run from the project folder:
    python3 staff.py

Function: staff_report(history)

Input:
    history (list of dict): the records in data/history.json.

Output (str): a plain-text report with three sections, in this order:
    1. Refused: every "refused" record (a possible attack): time, sender, subject, staff_note.
    2. Waiting for a person: every "human" record, grouped by office: time, sender, subject,
       staff_note. (When Yiyun's handoff adds urgency, list urgent ones first.)
    3. Answered with left-out sentences: every "answered" record whose left_out is not empty,
       with the sentences that were left out.
    Start with one line of totals, such as "20 emails: 13 answered, 5 human, 2 refused".
    Write "None" under a section that has no records.

Rules:
    - No LLM. This is plain Python, so it is always right.
    - Print only to the terminal. Never send this report by email or show it on a web page:
      it holds students' email addresses.

Test it: python3 staff.py     Test cases: team/miguel/cases.json
"""
from llm.utils import load_data


def staff_report(history):
    # TODO (Miguel): write this function.
    raise NotImplementedError("staff_report is not written yet")


# ---- The program starts here ----
print(staff_report(load_data("history.json")))

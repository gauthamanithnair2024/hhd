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


URGENCY_ORDER = {"high": 0, "normal": 1, "low": 2}


def describe(record):
    # One line for a record: time, sender and subject, with [URGENT] in front when urgency is high.
    line = record.get("time", "?") + " | " + record.get("email_id", "?") + " | " + record.get("subject", "")
    if record.get("urgency") == "high":
        line = "[URGENT] " + line
    return "- " + line


def refused_section(records):
    lines = ["REFUSED (possible attacks): " + str(len(records))]
    if len(records) == 0:
        lines.append("None")
    for record in records:
        lines.append(describe(record))
        lines.append("  Note: " + record.get("staff_note", ""))
    return lines


def human_section(records):
    lines = ["WAITING FOR A PERSON: " + str(len(records))]
    if len(records) == 0:
        lines.append("None")
        return lines

    # Group by office. Offices are sorted by name, with "unknown" last because staff must find its office.
    offices = {}
    for record in records:
        office = record.get("office") or "unknown"
        offices.setdefault(office, []).append(record)
    names = sorted(offices, key=lambda name: (name == "unknown", name))

    for office in names:
        # Urgent first, then by time. sorted() keeps the file order when two records tie.
        group = sorted(offices[office], key=lambda r: (URGENCY_ORDER.get(r.get("urgency"), 1), r.get("time", "")))
        lines.append(office + " (" + str(len(group)) + ")")
        for record in group:
            lines.append(describe(record))
            lines.append("  Note: " + record.get("staff_note", ""))
    return lines


def left_out_section(records):
    lines = ["ANSWERED WITH LEFT-OUT SENTENCES: " + str(len(records))]
    if len(records) == 0:
        lines.append("None")
    for record in records:
        lines.append(describe(record))
        for sentence in record["left_out"]:
            lines.append('  Left out: "' + sentence + '"')
    return lines


def staff_report(history):
    refused = [r for r in history if r.get("decision") == "refused"]
    human = [r for r in history if r.get("decision") == "human"]
    answered = [r for r in history if r.get("decision") == "answered"]
    left_out = [r for r in answered if r.get("left_out")]

    totals = (str(len(history)) + " emails: " + str(len(answered)) + " answered, " +
              str(len(human)) + " human, " + str(len(refused)) + " refused")
    other = len(history) - len(answered) - len(human) - len(refused)
    if other > 0:
        totals = totals + ", " + str(other) + " other"   # a record with no known decision: still count it

    lines = [totals, ""]
    lines = lines + refused_section(refused) + [""]
    lines = lines + human_section(human) + [""]
    lines = lines + left_out_section(left_out)
    return "\n".join(lines)


# ---- The program starts here ----
if __name__ == "__main__":
    print(staff_report(load_data("history.json")))

"""Phase 3 (Hans): upcoming deadlines and a calendar file the student can add to their calendar.

Function: upcoming_deadlines(policy, today)

Input:
    policy (dict): one policy from data/policies.json, with title, text and url.
    today (str): today's date as "YYYY-MM-DD", such as "2026-12-08".
    Sample: {"title": "Winter 2027 aid and tuition dates", "url": "https://...",
             "text": "The Winter 2027 tuition due date is January 22, 2027. ..."}, "2026-12-08"

Output (list of dict), sorted by date, only dates on or after today:
    what (str): the policy sentence that gives the date.
    date (str): the date as "YYYY-MM-DD".
    days_left (int): days from today to the date.
    Sample: [{"what": "The Winter 2027 tuition due date is January 22, 2027.",
              "date": "2027-01-22", "days_left": 45}]

Function: make_ics(deadlines, title)

Input:
    deadlines (list of dict): the output of upcoming_deadlines.
    title (str): the policy title, used in each event's name.

Output (str): the text of an .ics calendar file with one all-day event per deadline.
    The server attaches it to the reply email as "deadlines.ics".
    Sample start: "BEGIN:VCALENDAR\\r\\nVERSION:2.0\\r\\n..."

Rules:
    - Find and read the dates with code (for example a regex for "January 22, 2027"), not the LLM.
      Dates are the part where a mistake would hurt a student most.
    - A date range like "January 19, 2027 to March 12, 2027" gives two deadlines.
    - Return an empty list if the policy has no upcoming dates.

How it works: no LLM at all. upcoming_deadlines cuts the policy into sentences, finds each date
with the DATE_PATTERN regex from llm/details.py, turns it into a real date with Python's datetime,
and keeps the dates on or after today. make_ics writes the calendar text by hand (RFC 5545).

Test it: python3 llm/deadlines.py     Test cases: team/hans/cases.json
"""
import hashlib
import re
from datetime import date, datetime, timedelta, timezone

# This lets the file work both as "python3 llm/deadlines.py" and as "from llm.deadlines import ...".
if __package__:
    from .details import DATE_PATTERN
    from .utils import split_sentences
else:
    from details import DATE_PATTERN
    from utils import split_sentences

# The first three letters of a month name, so "January", "Jan." and "Sept." all work.
MONTH_NUMBERS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
                 "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def to_iso(date_text):
    """Turns "January 22, 2027" into "2027-01-22".
    Returns None for a date without a year (like "June 12"), because we can't know which year it is."""
    match = re.fullmatch(r"([A-Za-z]+)\.? (\d{1,2}), (\d{4})", date_text)
    if match is None:
        return None
    month = MONTH_NUMBERS[match.group(1)[:3].lower()]
    try:
        return date(int(match.group(3)), month, int(match.group(2))).isoformat()
    except ValueError:
        return None  # not a real day, such as "February 30, 2027"


def policy_sentences(text):
    """Like split_sentences, but "Feb. 3, 2027" is not cut after "Feb." as if a sentence ended there."""
    sentences = []
    for piece in split_sentences(text):
        last_word = sentences[-1].split()[-1] if sentences else ""
        if last_word.endswith(".") and last_word[:-1].lower() in ("jan", "feb", "mar", "apr", "jun", "jul",
                                                                   "aug", "sep", "sept", "oct", "nov", "dec"):
            sentences[-1] = sentences[-1] + " " + piece
        else:
            sentences.append(piece)
    return sentences


def upcoming_deadlines(policy, today):
    today_date = date.fromisoformat(today)
    deadlines = []
    for sentence in policy_sentences(policy["text"]):
        # A range like "January 19, 2027 to March 12, 2027" has two dates, so it gives two deadlines.
        for date_text in DATE_PATTERN.findall(sentence):
            iso = to_iso(date_text)
            if iso is None:
                continue
            days_left = (date.fromisoformat(iso) - today_date).days
            if days_left < 0:
                continue  # this date has already passed
            deadline = {"what": sentence, "date": iso, "days_left": days_left}
            if deadline not in deadlines:
                deadlines.append(deadline)
    deadlines.sort(key=lambda deadline: deadline["date"])
    return deadlines


def escape_text(text):
    """In an .ics file, a backslash, a semicolon, a comma and a new line must be written with a backslash."""
    return (text.replace("\\", "\\\\").replace(";", "\\;")
                .replace(",", "\\,").replace("\n", "\\n"))


def fold(line):
    """An .ics line can be at most 75 bytes long. A longer line is cut, and each next piece
    starts with a space, which tells the calendar app that the line goes on."""
    pieces = []
    limit = 75
    while len(line.encode("utf-8")) > limit:
        cut = limit
        while len(line[:cut].encode("utf-8")) > limit:
            cut -= 1  # never cut a letter that takes more than one byte in half
        pieces.append(line[:cut])
        line = line[cut:]
        limit = 74  # the space at the start of the next piece counts too
    pieces.append(line)
    return "\r\n ".join(pieces)


def make_ics(deadlines, title):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR",
             "VERSION:2.0",
             "PRODID:-//Husky Help Desk//Deadlines//EN",
             "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH"]
    for deadline in deadlines:
        start = date.fromisoformat(deadline["date"])
        end = start + timedelta(days=1)  # an all-day event ends on the next day
        # The same deadline always gets the same id, so adding the file twice does not make two events.
        uid = hashlib.md5((title + deadline["date"] + deadline["what"]).encode("utf-8")).hexdigest()
        lines += ["BEGIN:VEVENT",
                  "UID:" + uid + "@husky-help-desk",
                  "DTSTAMP:" + stamp,
                  "DTSTART;VALUE=DATE:" + start.strftime("%Y%m%d"),
                  "DTEND;VALUE=DATE:" + end.strftime("%Y%m%d"),
                  "SUMMARY:" + escape_text(title + ": " + deadline["what"]),
                  "DESCRIPTION:" + escape_text(deadline["what"]),
                  "TRANSP:TRANSPARENT",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


# ---------- Tests ----------

def ics_problems(ics, deadlines):
    """Returns a list of problems with the calendar text (an empty list means it looks valid)."""
    problems = []
    if not ics.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n") or not ics.endswith("END:VCALENDAR\r\n"):
        problems.append("does not start or end like a calendar")
    if "\n" in ics.replace("\r\n", ""):
        problems.append("has a line break without \\r")
    lines = ics.split("\r\n")[:-1]
    for line in lines:
        if len(line.encode("utf-8")) > 75:
            problems.append("line longer than 75 bytes: " + line[:30])
    if ics.count("BEGIN:VEVENT") != len(deadlines) or ics.count("END:VEVENT") != len(deadlines):
        problems.append("wrong number of events")
    unfolded = ics.replace("\r\n ", "")
    starts = re.findall(r"DTSTART;VALUE=DATE:(\d{8})", unfolded)
    ends = re.findall(r"DTEND;VALUE=DATE:(\d{8})", unfolded)
    for deadline, start, end in zip(deadlines, starts, ends):
        day = date.fromisoformat(deadline["date"])
        if start != day.strftime("%Y%m%d") or end != (day + timedelta(days=1)).strftime("%Y%m%d"):
            problems.append("wrong start or end for " + deadline["date"])
    return problems


def run_cases():
    import json
    from pathlib import Path
    from utils import load_data

    policies = {policy["id"]: policy for policy in load_data("policies.json")}
    cases_file = Path(__file__).parent.parent / "team" / "hans" / "cases.json"
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    passed = 0
    for number, case in enumerate(cases, start=1):
        policy = policies[case["policy_id"]]
        deadlines = upcoming_deadlines(policy, case["today"])
        problems = []
        dates = [deadline["date"] for deadline in deadlines]
        if dates != case["expected_dates"]:
            problems.append("dates " + str(dates) + ", expected " + str(case["expected_dates"]))
        if "expected_days_left" in case:
            days = [deadline["days_left"] for deadline in deadlines]
            if days != case["expected_days_left"]:
                problems.append("days_left " + str(days) + ", expected " + str(case["expected_days_left"]))
        for deadline in deadlines:
            if deadline["what"] not in policy["text"]:
                problems.append("what is not a policy sentence: " + deadline["what"])
        if deadlines:
            problems += ics_problems(make_ics(deadlines, policy["title"]), deadlines)
        if problems:
            print(f"FAIL {number:2}. {case['policy_id']} {case['today']}: " + "; ".join(problems))
        else:
            passed += 1
            print(f"ok   {number:2}. {case['policy_id']} {case['today']}: {case['note']}")
    print(f"\n{passed} of {len(cases)} cases passed ({100 * passed / len(cases):.0f}%)")


if __name__ == "__main__":
    policy = {"title": "Winter 2027 aid and tuition dates", "url": "https://example.com",
              "text": "The Winter 2027 tuition due date is January 22, 2027. "
                      "A Late Payment Fee is added to unpaid tuition balances on January 25, 2027."}
    deadlines = upcoming_deadlines(policy, "2026-12-08")
    print(deadlines)
    print(make_ics(deadlines, policy["title"]))
    run_cases()

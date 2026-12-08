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
    - You can use extract() from llm/details.py to get the dates, then turn each one into YYYY-MM-DD.
    - A date range like "January 19, 2027 to March 12, 2027" gives two deadlines.
    - Return an empty list if the policy has no upcoming dates.

Test it: python3 llm/deadlines.py     Test cases: team/hans/cases.json
"""


def upcoming_deadlines(policy, today):
    # TODO (Hans): write this function.
    raise NotImplementedError("upcoming_deadlines is not written yet")


def make_ics(deadlines, title):
    # TODO (Hans): write this function.
    raise NotImplementedError("make_ics is not written yet")


if __name__ == "__main__":
    policy = {"title": "Winter 2027 aid and tuition dates", "url": "https://example.com",
              "text": "The Winter 2027 tuition due date is January 22, 2027. "
                      "A Late Payment Fee is added to unpaid tuition balances on January 25, 2027."}
    deadlines = upcoming_deadlines(policy, "2026-12-08")
    print(deadlines)
    print(make_ics(deadlines, policy["title"]))

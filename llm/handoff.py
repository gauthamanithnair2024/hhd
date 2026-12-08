"""Phase 3 (Yiyun): writes the handoff email that tells office staff a student is waiting for them.

Function: make_handoff(record, urgency)

Input:
    record (dict): the history record for a "human" email (see data/history.json). It has time,
                   email_id, subject, body, language, office, decision, reply, policy, left_out
                   and staff_note.
    urgency (str): "high", "normal" or "low", from the Sorter's classify().
    Sample: {"email_id": "maya.ross@example.com", "subject": "Late drop", "office": "registrar",
             "body": "Hello, I missed the drop deadline because I was sick. Can you approve a late drop?",
             "decision": "human", "staff_note": "A staff member must review ...", ...}, "high"

Output (dict):
    subject (str): starts with "[URGENT] " when urgency is high, then the office and a short topic.
    body (str): plain text for staff: who wrote, which office, a one-sentence summary of what
                the student wants, the staff_note, and the student's original message at the end.
    priority (str): "urgent" when urgency is high, otherwise "normal".
    Sample: {"subject": "[URGENT] registrar: late drop request from maya.ross@example.com",
             "body": "Student: maya.ross@example.com\\nOffice: registrar\\nSummary: ...",
             "priority": "urgent"}

Rules:
    - The one-sentence summary can come from ollama.generate() (an internal step). If the LLM
      fails, use the email's subject as the summary. Never raise an error.
    - Do not add anything from data/private_records.json or from other students' emails.
    - The server sends this email only to our own staff test inbox, never to a real UW office.

Test it: python3 llm/handoff.py     Test cases: team/yiyun/cases.json
"""


def make_handoff(record, urgency):
    # TODO (Yiyun): write this function.
    raise NotImplementedError("make_handoff is not written yet")


if __name__ == "__main__":
    record = {"time": "2026-12-01 13:45", "email_id": "maya.ross@example.com", "subject": "Late drop",
              "body": "Hello, I missed the drop deadline because I was sick. Can you approve a late drop? Maya",
              "language": "English", "office": "registrar", "decision": "human",
              "reply": "Hello, ...", "policy": None, "left_out": [],
              "staff_note": "A staff member must review the student's individual request."}
    print(make_handoff(record, "high"))

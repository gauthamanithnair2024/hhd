"""HHD.B Privacy: hides names, student numbers, phone numbers and email addresses before a question is saved.

Function: redact(text)

Input:
    text (str): a student's question in English.
    Sample: "I am Sam Lee, student number 2412345. How do I reset my UW NetID password?"

Output (dict):
    redacted_text (str): the text with each item replaced by [NAME], [STUDENT_NUMBER], [PHONE] or [EMAIL].
                         Names of UW offices, websites and systems (such as MyUW) stay.
    items_hidden (int): how many items were hidden.
    Sample: {"redacted_text": "I am [NAME], student number [STUDENT_NUMBER]. How do I reset my UW NetID password?",
             "items_hidden": 2}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/privacy.py      Score it: python3 score.py privacy
"""
import ollama
import re
# This lets the file work both as "python3 llm/privacy.py" and as "from llm.privacy import ...".
if __package__:
    from .utils import read_json
    from .model import MODEL
else:
    from utils import read_json
    from model import MODEL

PLACEHOLDERS = {"names": "[NAME]", "student_numbers": "[STUDENT_NUMBER]", "phones": "[PHONE]", "emails": "[EMAIL]"}
# The LLM sometimes lists these words as names. They are never names, so never hide them.
NOT_NAMES = ["someone", "somebody", "anyone", "everyone", "nobody", "neighbor", "neighbors",
             "owner", "resident", "residents", "we", "they", "i", "me", "my"]


instruction = """You are a precise information-extraction tool. You do not rewrite or summarize text.
Given a student's question, extract only items that appear in it. """

context = """Find:
- names: full or partial person names (not UW offices, systems, or buildings)
- student_numbers: 7-digit student numbers
- phones: phone numbers, in any format
- emails: email addresses (must contain "@")
- uw_terms: UW offices, websites, systems, libraries, buildings, or other public UW terms  """

examples = """ 
Example 1: {
Query: "I am Sam Lee, student number 2412345. How do I reset my UW NetID password?"
Return: {"names": ["Sam Lee"], "student_numbers": ["2412345"], "phones": [], "emails": [], "uw_terms": ["UW NetID"]}.
}

Example 2: {
Query: "I am Miguel and like anyone I am looking for the UW sports mail to send a complain, please text me at +52 4422825448"
Return: {"names": ["Miguel"], "student_numbers": [], "phones": ["+52 4422825448"], "emails": [], "uw_terms": ["UW sports"]}.
 
}

Example 3: {
Query: "I am Jorge Arturo de la Peña, how can I get a book from Suzallo library? btw my Uw id is 3416433 and mail is JAVP@uw.edu"
Return: {"names": ["Jorge Arturo de la Peña"], "student_numbers": ["3416433"], "phones": [], "emails": ["JAVP@uw.edu"], "uw_terms": ["Suzallo library"]}.
}

"""

output_format = """Copy every item EXACTLY as it appears in the query. Do not normalize, translate, reformat, or fix capitalization.
If a category has nothing, return an empty list for it. Do not invent items to fill the schema.
Output ONLY JSON with this format
 : {"names": [...], "student_numbers": [...], "phones": [...], "emails": [...], "uw_terms": [...]}."""


def build_prompt(text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {text}
Output:</query>"""
    return prompt

def should_hide(word, key, input_text, uw_terms):

    if not word or word not in input_text:
        return input_text, 0

    if key == "names":
        if word.lower() in NOT_NAMES or word[0].islower() or len(word) == 1:
            return input_text, 0
        
        if any(term and (word.lower() in term.lower() or term.lower() in word.lower()) for term in uw_terms):
            return input_text, 0
    
    if key == "emails" and "@" not in word:
        return input_text, 0

    if key == "names":
        pattern = r"\b" + re.escape(word) + r"\b"
    else:
        pattern = r"(?<!\w)" + re.escape(word) + r"(?!\w)"

    return re.subn(pattern, PLACEHOLDERS[key], input_text)
 

def redact(text):

    prompt = build_prompt(text)
    needed_keys = list(PLACEHOLDERS.keys()) + ["uw_terms"]
    terms = {}

    for consult in range(3):     
        ollama_reply = ollama.generate(model=MODEL, prompt=prompt, format="json", options={"num_predict": 500, "temperature": 0})
        terms = read_json(ollama_reply.response)
        good_response = True 

        if terms == {}:
            good_response = False 
        else: 
            for key in needed_keys:
                if key not in terms or type(terms[key]) != list:
                    good_response = False
        
        if good_response: 
            break

    if not good_response:
        raise ValueError("Ollama gave 3 answers that could not be used.")


    redacted_items = 0

    for key in PLACEHOLDERS:
        for item in terms[key]:
            text, n = should_hide(item, key, text, terms["uw_terms"])
            redacted_items = redacted_items + n
    
    
    redact_output = {"redacted_text": text, "items_hidden": redacted_items}

    return redact_output
  


if __name__ == "__main__":
    text = input("Text: ")
    result = redact(text)
    print(result)

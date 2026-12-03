"""HHD.E Language: finds the language of a student's question and translates it to English.

Function: to_english(text)

Input:
    text (str): the question, in any language.
    Sample: "¿Cuál es la fecha límite para la FAFSA?"

Output (dict):
    language (str): the language name in English, such as "English", "Spanish" or "Korean".
    english_text (str): the question in English (the same text if it is already English).
                        UW names such as FAFSA, MyUW, Register.UW, Duo and I-20 stay exactly the same.
    Sample: {"language": "Spanish", "english_text": "What is the deadline for the FAFSA?"}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/language.py      Score it: python3 score.py language
"""
import ollama

# This lets the file work both as "python3 llm/language.py" and as "from llm.language import ...".
if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction = """You are a language assistant for UW students.
Identify the language of the student's question.
Translate the question into English."""

context = """The question may be written in any language.
Use the language name in English, such as English, Spanish,
Chinese, Korean, or Thai.

If the question is already in English, keep the original
question exactly as written.

If the question is not in English, translate it into
natural English without changing its meaning.

Keep UW-specific names exactly the same, including
FAFSA, MyUW, Register.UW, Duo, and I-20.

Do not add information that was not in the question."""

examples = """Question: Where can I get my student ID?
Output: {"language": "English", "english_text": "Where can I get my student ID?"}

Question: ¿Cómo puedo cambiar mi contraseña?
Output: {"language": "Spanish", "english_text": "How can I change my password?"}

Question: ฉันจะเข้าสู่ระบบ Duo ได้อย่างไร?
Output: {"language": "Thai", "english_text": "How can I log in to Duo?"}"""

output_format = """Return only a valid JSON object with exactly two keys:
"language" and "english_text".

"language" must be a string containing the detected
language name in English.

"english_text" must be a non-empty string containing
the English translation of the question.

If the original question is in English, return it
exactly as written.

Do not include explanations, Markdown, or any
additional text outside the JSON object."""

def build_prompt(text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {text}
Output:</query>"""
    return prompt


def to_english(text):
    prompt = build_prompt(text)

    tries = 0
    valid = False

    while tries < 3 and not valid:
        output = ollama.generate(
            model="llama3.2",
            prompt=prompt,
            format="json",
            options={"num_predict": 500}
        )

        answer = read_json(output.response)

        tries = tries + 1

        valid = (
            isinstance(answer.get("language"), str)
            and isinstance(answer.get("english_text"), str)
            and len(answer.get("english_text").strip()) > 0
        )

    if valid:
        if answer["language"] == "English":
            answer["english_text"] = text

        return answer

    raise ValueError("Could not get a valid translation")

if __name__ == "__main__":
    text = input("Question: ")
    print(to_english(text))

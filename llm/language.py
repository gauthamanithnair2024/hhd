"""HHD.E Language: detects the language of a student's message
and translates the entire message into English."""

import ollama
import re

if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction = """You are a language assistant for UW students.
Identify the actual language in which the message is written.
Translate the entire message into English.

Detect the language using the words and grammar of the message,
not the topic, country, nationality, food, or language mentioned.

For example, a message written in English about Thai food,
Chinese restaurants, or Spanish classes is still English.

The message may be a short question or a complete email.
Preserve greetings, questions, names, dates, and closings.
Translate only the actual message in the query.
Do not copy answers from the examples.
Do not answer the student's question."""

context = """The message may be written in any language.
Use the language name in English, such as English,
Spanish, Chinese, Korean, or Thai.

If the message is already in English, keep it exactly
as written.

Otherwise, translate the entire message into natural
English without changing its meaning.

Preserve greetings, questions, names, dates, and closings.

Pay attention to academic terms such as tuition,
course registration, course withdrawal, and deadlines.

Chinese academic terms:
退课 means dropping a course.
逾期退课 means late course withdrawal.
学费 means tuition.

Keep UW-specific names exactly the same, including
FAFSA, MyUW, Register.UW, Duo, and I-20.

Do not add or remove information."""

examples = """Message: Where can I get my student ID?
Output: {"language": "English", "english_text": "Where can I get my student ID?"}

Message: Hola, ¿cómo puedo cambiar mi contraseña? Gracias, Ana.
Output: {"language": "Spanish", "english_text": "Hello, how can I change my password? Thank you, Ana."}

Message: 请问如何注册课程？
Output: {"language": "Chinese", "english_text": "How can I register for courses?"}"""

output_format = """Return only a valid JSON object with exactly two keys:
"language" and "english_text".

"language" must be a string containing the detected
language name in English.

"english_text" must be a non-empty string containing
the English translation of the entire message.

If the original message is in English, return it
exactly as written.

Do not include explanations, Markdown, or additional
text outside the JSON object."""

def build_prompt(text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Message: {text}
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
            options={"num_predict": 500, "temperature": 0}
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


# ---------- Phase 3 (Weiwei): reply in the student's language ----------

def from_english(text, language):
    """Translates the assistant's English reply into the student's language.

    Input:
        text (str): the reply body in English, already checked by Fact Checking.
        language (str): the language to_english found, such as "Thai", "Spanish" or "English".
        Sample: "The Winter 2027 tuition due date is January 22, 2027.", "Spanish"

    Output (dict):
        language (str): the language of the returned text.
        text (str): the reply in that language.
        Sample: {"language": "Spanish",
                 "text": "La fecha límite para pagar la matrícula de invierno 2027 es el 22 de enero de 2027."}

    Rules:
        - If language is "English" or "unknown", return the text unchanged (no LLM call).
        - Every number in the English text (like 2027, 22, $20) must also be in the translation,
          written with the same digits. Check this with code; if it fails, ask again (up to 3 tries).
        - If it still fails, return the English text with language "English". Never raise an error:
          an English reply is better than no reply.
        - Use ollama.generate() with temperature 0 (this is an internal step).

    Test it: python3 llm/language.py     Test cases: team/weiwei/cases.json
    """


    if language in ["English", "unknown"]:
        return {"language": "English", "text": text}


    original_numbers = re.findall(r"[0-9]+", text)
    original_amounts = re.findall(r"[$][0-9]+(?:,[0-9]{3})*(?:[.][0-9]+)?", text)
    original_times = re.findall(r"\b[0-9]+(?::[0-9]{2})? (?:AM|PM)\b", text)

    prompt = f"""<instruction>
You are a professional translator for UW students.
Translate the English reply into {language}.
The reply must be written in {language}, not English.
Use natural, polite, and accurate language.
</instruction>

<context>
Preserve all names, dates, numbers, prices, and UW terms.
Keep the same digits and currency symbols.
Do not change years or convert currencies.
Keep currency amounts exactly as written.
For example, $25 must remain $25, not 25美元.
Never replace the dollar sign with words.

Keep time expressions exactly as written.
For example, 9 AM, 5 PM, and 11:59 PM must remain unchanged.
Do not convert times into a 24-hour format.

Translate only the meaning of the original text.
Do not add tuition or other academic terms unless
they appear in the original text.
Do not add or remove information.

Tuition fee in Thai means ค่าเล่าเรียน.
Tuition fee in Chinese means 学费.
Tuition fee in Spanish means matrícula.

Application fee in Spanish means tarifa de solicitud.
Application fee is different from tuition fee.
Complete credits means completar créditos, not matrícula.

For Thai translations:
Submit documents means ส่งเอกสาร.
Submit an application means ส่งใบสมัคร.
Business days means วันทำการ.

A deadline means the latest time to complete an action.
When "by" appears before a date or time, it means
"no later than", not "on" or "closing time".

In Thai, use ภายใน or ไม่เกิน for deadlines.
In Spanish, use a más tardar for deadlines.
In Chinese, use 最迟 or 不晚于 for deadlines.

Preserve whether an action is required or optional.
Do not turn instructions into suggestions.
Do not describe a deadline as an office closing time.
Preserve the original meaning without adding information.
Use simple, natural, and polite sentences.


For Chinese dates, write month names using Chinese
characters, such as 一月 for January.
</context>

<examples>
English: The tuition fee is $500.
Thai: ค่าเล่าเรียนคือ $500

English: The deadline is January 22, 2027.
Chinese: 截止日期为2027年一月22日。

English: The deadline is January 22, 2027.
Spanish: La fecha límite es el 22 de enero de 2027.
English: The replacement student ID costs $25.
Chinese: 补办学生证的费用为$25。

English: The total fee is $150, including a $20 service fee.
Chinese: 总费用为$150，其中包括$20的服务费。

English: The office opens at 9 AM and closes at 5 PM.
Thai: สำนักงานเปิดเวลา 9 AM และปิดเวลา 5 PM

English: The payment is due at 11:59 PM.
Thai: กำหนดชำระเงินภายในเวลา 11:59 PM
</examples>

<output_format>
Return only the translated text in {language}.
Do not return the original English text.
Do not include explanations or language labels.
</output_format>

<query>
English: {text}
{language}:
</query>"""

    tries = 0

    while tries < 3:
        tries = tries + 1

        try:
            output = ollama.generate(
                model="llama3.2",
                prompt=prompt,
                options={"temperature": 0, "num_predict": 1000}
            )

            translated = output.response.strip()

            translated = output.response.strip()
            translated_numbers = re.findall(r"[0-9]+", translated)

            translated_numbers = re.findall(r"[0-9]+", translated)

            valid = (
                len(translated) > 0
                and translated != text.strip()
                and sorted(original_numbers) == sorted(translated_numbers)
                and all(amount in translated for amount in original_amounts)
                and all(time in translated for time in original_times)
            )

            if valid:
                return {"language": language, "text": translated}

            prompt = prompt + f"""
Previous translation was invalid.
Translate into {language}, not English.
Keep all original numbers exactly the same.
Return only the corrected translation.
"""

        except Exception:
            continue

    return {"language": "English", "text": text}


if __name__ == "__main__":
    text = input("Question: ")
    print(to_english(text))
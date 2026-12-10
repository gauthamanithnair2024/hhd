"""HHD.E Language: detects the language of a student's message
and translates the entire message into English."""

import ollama
import re

if __package__:
    from .utils import read_json, split_sentences
    from .model import MODEL
else:
    from utils import read_json, split_sentences
    from model import MODEL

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
            model=MODEL,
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

# The same short phrases are in every reply. The LLM often adds made-up text around them,
# so we translate them with this table instead. A language that is not here keeps them in English.
FIXED_PHRASES = {
    "Hello,": {"Thai": "สวัสดีครับ/ค่ะ", "Chinese": "您好，", "Spanish": "Hola,",
               "Vietnamese": "Xin chào,", "Korean": "안녕하세요,", "Japanese": "こんにちは。"},
    "Best regards,": {"Thai": "ขอแสดงความนับถือ", "Chinese": "此致敬礼，", "Spanish": "Saludos cordiales,",
                      "Vietnamese": "Trân trọng,", "Korean": "감사합니다,", "Japanese": "よろしくお願いいたします。"},
    "The policy also says:": {"Thai": "นโยบายยังระบุว่า:", "Chinese": "政策还说明：", "Spanish": "La política también dice:",
                              "Vietnamese": "Chính sách cũng nêu:", "Korean": "정책에는 다음 내용도 있습니다:",
                              "Japanese": "規定には次のようにも書かれています："},
    "You can read more here:": {"Thai": "อ่านเพิ่มเติมได้ที่:", "Chinese": "更多信息请见：", "Spanish": "Puede leer más aquí:",
                                "Vietnamese": "Bạn có thể đọc thêm tại đây:", "Korean": "자세한 내용은 여기에서 볼 수 있습니다:",
                                "Japanese": "詳しくはこちら："},
    "Upcoming deadlines:": {"Thai": "กำหนดเวลาที่กำลังจะมาถึง:", "Chinese": "即将到来的截止日期：",
                            "Spanish": "Próximas fechas límite:", "Vietnamese": "Các hạn chót sắp tới:",
                            "Korean": "다가오는 마감일:", "Japanese": "今後の締め切り："},
}

# Letters that a translation into these languages must have.
SCRIPTS = {"Thai": r"[\u0E00-\u0E7F]", "Chinese": r"[\u4E00-\u9FFF]", "Japanese": r"[\u3040-\u30FF\u4E00-\u9FFF]",
           "Korean": r"[\uAC00-\uD7AF]", "Hindi": r"[\u0900-\u097F]", "Arabic": r"[\u0600-\u06FF]",
           "Russian": r"[\u0400-\u04FF]"}
CHINESE_LETTERS = r"[\u4E00-\u9FFF]"


def fixed_phrase(phrase, language):
    # The phrase from the table, or the English phrase if the table has no such language.
    return FIXED_PHRASES[phrase].get(language, phrase)


def looks_like_a_translation(sentence, translated, language):
    """Code checks that catch the LLM adding things: more lines, notes, brackets,
    a much longer text, or letters from the wrong language."""
    if "\n" in translated or "[" in translated or "note" in translated.lower():
        return False
    if "(" in translated and "(" not in sentence:
        return False
    if len(translated) > 3 * len(sentence) + 20:
        return False
    if language in SCRIPTS and re.search(SCRIPTS[language], translated) is None:
        return False
    if language not in ["Chinese", "Japanese"] and re.search(CHINESE_LETTERS, translated):
        return False
    return True


# Small words that do not change the meaning. They are skipped when we compare two sentences.
SMALL_WORDS = ["a", "an", "the", "is", "are", "be", "to", "of", "for", "and", "or", "in", "on", "at", "by",
               "your", "you", "it", "this", "that", "with", "can", "will", "each", "per", "from", "as"]


def meaning_words(sentence):
    # The important words of an English sentence: lowercase, no punctuation, no small words,
    # and no "s" at the end, so "transcripts" and "transcript" count as the same word.
    cleaned = ""
    for letter in sentence.lower():
        if letter.isalnum() or letter == "$":
            cleaned += letter
        else:
            cleaned += " "
    result = set()
    for word in cleaned.split():
        if word in SMALL_WORDS:
            continue
        if len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        result.add(word)
    return result


def same_meaning(sentence, translated):
    """Translates the translation back to English and compares it with the English sentence.
    True if most important words match in both directions: nothing was lost, nothing was added."""
    try:
        back = to_english(translated)["english_text"]
    except Exception:
        return False
    original_words = meaning_words(sentence)
    back_words = meaning_words(back)
    if len(original_words) == 0 or len(back_words) == 0:
        return False
    found = len(original_words & back_words)
    return found >= 0.7 * len(original_words) and found >= 0.7 * len(back_words)


def translate_sentence(sentence, language):
    """Translates one English sentence. Returns the translation, or None if every try failed
    the check (the same numbers, dollar amounts and times as the English sentence)."""
    original_numbers = re.findall(r"[0-9]+", sentence)
    original_amounts = re.findall(r"[$][0-9]+(?:,[0-9]{3})*(?:[.][0-9]+)?", sentence)
    original_times = re.findall(r"\b[0-9]+(?::[0-9]{2})? (?:AM|PM)\b", sentence)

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

A transcript is a record of grades, not tuition.
Transcript in Spanish means certificado de estudios, never matrícula.
Transcript in Thai means ใบแสดงผลการเรียน.
Transcript in Chinese means 成绩单.
Late Payment Fee in Spanish means recargo por pago atrasado.
Late Payment Fee in Thai means ค่าปรับการชำระเงินล่าช้า.
Late Payment Fee in Chinese means 逾期付款费.
Change of Registration Fee in Spanish means tarifa por cambio de inscripción.
Change of Registration Fee in Thai means ค่าธรรมเนียมการเปลี่ยนแปลงการลงทะเบียน.
Change of Registration Fee in Chinese means 注册变更费.
Financial aid in Spanish means ayuda financiera. In Thai: ความช่วยเหลือทางการเงิน. In Chinese: 助学金.
Travel signature in Spanish means firma de viaje. In Thai: ลายเซ็นเดินทาง. In Chinese: 旅行签字.
Keep these names in English: Parchment, MyUW, MyISSS, Register.UW, Identity.UW, StarRez, FAFSA, WASFA, UW NetID, Duo, I-20, DS-2019, OPT.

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

English: The deadline is May 14, 2031.
Chinese: 截止日期为2031年五月14日。

English: The deadline is May 14, 2031.
Spanish: La fecha límite es el 14 de mayo de 2031.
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
English: {sentence}
{language}:
</query>"""

    tries = 0
    while tries < 3:
        tries = tries + 1
        try:
            output = ollama.generate(
                model=MODEL,
                prompt=prompt,
                options={"temperature": 0, "num_predict": 300}
            )
        except Exception:
            continue
        translated = output.response.strip()
        translated_numbers = re.findall(r"[0-9]+", translated)

        valid = (
            len(translated) > 0
            and translated != sentence.strip()
            and sorted(original_numbers) == sorted(translated_numbers)
            and all(amount in translated for amount in original_amounts)
            and all(time in translated for time in original_times)
            and looks_like_a_translation(sentence, translated, language)
            and same_meaning(sentence, translated)
        )
        if valid:
            return translated

        prompt = prompt + f"""
Previous translation was invalid.
Translate into {language}, not English.
Keep all original numbers exactly the same.
Return only the corrected translation.
"""
    return None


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

    How it works: the reply is translated one sentence at a time, because llama3.2 translates a
    short sentence well but drops or adds dates in a long reply. Lines with a web link stay as they
    are. If one sentence fails the number check 3 times, only that sentence stays in English.
    Each translated sentence is translated back to English to check it still means the same.
    Greetings and headings come from the FIXED_PHRASES table, and the English reply is added
    below the translation, so the student always has the exact policy words.

    Test it: python3 llm/language.py     Test cases: team/weiwei/cases.json
    """
    if language in ["English", "unknown"]:
        return {"language": "English", "text": text}

    translated_any = False
    new_lines = []
    for line in text.split("\n"):
        # Empty lines and our name stay as they are.
        if line.strip() == "" or line.strip() == "Husky Help Desk":
            new_lines.append(line)
            continue

        # Whole lines from the table, like "Hello," or "Best regards,".
        if line.strip() in FIXED_PHRASES:
            new_lines.append(fixed_phrase(line.strip(), language))
            continue

        # A line that starts with a phrase from the table, like "The policy also says: ...".
        start = ""
        rest = line
        for phrase in FIXED_PHRASES:
            if line.startswith(phrase):
                start = fixed_phrase(phrase, language) + " "
                rest = line[len(phrase):].strip()
        # A list line like "- 2027-01-22: ..." keeps its "- " in front.
        if line.startswith("- "):
            start = "- "
            rest = line[2:]

        # A web link and the page title must stay exact, so the rest of that line is not translated.
        if "http" in rest:
            new_lines.append(start + rest)
            continue

        new_sentences = []
        for sentence in split_sentences(rest):
            translated = translate_sentence(sentence, language)
            if translated is None:
                new_sentences.append(sentence)   # this sentence stays in English
            else:
                new_sentences.append(translated)
                translated_any = True
        new_lines.append(start + " ".join(new_sentences))

    if not translated_any:
        return {"language": "English", "text": text}
    # The English reply stays below the translation, so the student always has the exact policy words.
    return {"language": language, "text": "\n".join(new_lines) + "\n\n---\nEnglish:\n\n" + text}


if __name__ == "__main__":
    text = input("Question: ")
    print(to_english(text))
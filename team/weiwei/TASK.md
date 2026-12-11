# Weiwei: reply in the student's language

Write `from_english(text, language)` at the bottom of `llm/language.py`.
The full contract is in the function's docstring.

A Thai email should get a Thai reply, a Spanish email a Spanish reply, and an English email stays English.

Checklist:
- [ ] "English" or "unknown" returns the text unchanged, with no LLM call
- [ ] Every number in the English text is also in the translation (checked with code)
- [ ] Up to 3 tries, then fall back to the English text (never raise an error)
- [ ] `ollama.generate()` with `temperature: 0`
- [ ] About 20 cases in `team/weiwei/cases.json` (mix of Thai, Chinese, Spanish, English, and replies with dates and $ amounts)

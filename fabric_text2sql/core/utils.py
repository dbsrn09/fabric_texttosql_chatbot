import re
from datetime import datetime, timedelta


def get_kst_now():
    return (datetime.utcnow() + timedelta(hours=9)).strftime('%Y-%m-%d %H:%M:%S')


def get_today_date():
    return datetime.now().strftime('%Y-%m-%d')


def simplify_description(description, max_length=100):
    if not description:
        return ""
    first_sentence = description.split('.')[0]
    if '(' in first_sentence and ')' in first_sentence:
        return first_sentence.split(')')[0] + ')'
    return first_sentence[:max_length]


def extract_json(text):
    text = re.sub(r'^```(json)?\s*|\s*```$', '', text.strip(), flags=re.MULTILINE)
    start = text.find('{')
    if start == -1:
        return text
    depth = 0
    for i, char in enumerate(text[start:], start):
        if char == '{':
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0:
                return text[start:i+1]
    return text

"""Простая классификация по правилам и осторожный поиск по базе."""

import re
import sqlite3
import tickets
from uuid import uuid4
from event_log import record
from difflib import SequenceMatcher

from router import choose
from knowledge_base import KNOWLEDGE_BASE
from report import build_report


CATEGORIES = {
    'question': 'Вопрос по базе знаний',
    'request': 'Заявка',
    'complaint': 'Жалоба',
    'unknown': 'Непонятно или вне темы',
}


def normalize(text):
    """Убираем различия в регистре, букве ё и знаках препинания."""
    text = text.lower().replace('ё', 'е')
    text = re.sub(r'\b(?:wi[\s‐‑-]?fi|вай[\s‐‑-]?фа(?:й|ю|я|ем))\b', 'wifi', text)
    return ' '.join(re.findall(r'\w+', text))


def find_by_keywords(text):
    """Ищем целые слова и фразы в уже нормализованном сообщении."""
    # В базе есть подсказка только про пароль от сети.
    if re.search(r'\bпароль от (?!wifi\b|сети\b)', text):
        return None
    padded = f' {text} '
    answers = []
    for item in KNOWLEDGE_BASE:
        if text in item.get('aliases', ()):
            return item['answer']
        if any(f' {phrase} ' in padded for phrase in item['keywords']):
            answers.append(item['answer'])
    if len(answers) == 1:
        return answers[0]
    return None


def find_answer(message):
    """Сначала сравниваем вопросы целиком, затем ищем ключевые слова."""
    text = normalize(message)
    if not text:
        return None

    matches = []
    for item in KNOWLEDGE_BASE:
        question = normalize(item['question'])
        if text == question:
            return item['answer']
        # Сходство строк от 0 до 1. Это не вероятность правильного ответа.
        score = SequenceMatcher(None, text, question).ratio()
        matches.append((score, item['answer']))

    matches.sort(key=lambda item: item[0], reverse=True)
    if not matches:
        return None
    best_score, answer = matches[0]
    second_score = matches[1][0] if len(matches) > 1 else 0
    if best_score >= 0.75 and best_score - second_score >= 0.10:
        return answer
    return find_by_keywords(text)


def needs_admin(text):
    """Распознаём прямые просьбы к администратору по нормализованному тексту."""
    patterns = (
        r'(?:нужна|требуется) помощь администратора',
        r'(?:нужно|требуется) вмешательство администратора',
        r'(?:нужны|требуются) действия администратора',
        r'(?:нужен|требуется) администратор',
        r'(?:позови|позовите|вызови|вызовите|подключите) администратора',
        r'(?:соедини|соедините|свяжи|свяжите)(?: меня)? с администратором',
        r'(?:передай|передайте|направьте) (?:мою заявку |заявку |обращение |это )?администратору',
        r'(?:зарегистрируй|зарегистрируйте|прошу зарегистрировать) (?:мое |мой )?(?:устройство|роутер|ноутбук)',
    )
    # «Мне нужен администратор» и «не нужен администратор» различаются словом «не».
    return any(re.search(r'(?<!\bне )\b' + pattern + r'\b', text) for pattern in patterns)


def classify(message):
    text = normalize(message)
    # Жалоба имеет приоритет перед заявкой, а заявка - перед вопросом.
    complaint_phrases = ('жалоба', 'пожаловаться', 'жалуюсь', 'недоволен',
                         'недовольна', 'безобразие')
    request_phrases = ('оставьте заявку', 'создай заявку',
                       'создать заявку', 'зарегистрируй заявку',
                       'зарегистрировать заявку', 'прошу починить',
                       'вызовите мастера')
    words = set(text.split())
    if re.search(r'\b(искрит|искрится|дымится|задымилась|оголенный провод|запах гари|пахнет гарью|бьет током)\b', text):
        return 'request'
    if words.intersection(complaint_phrases):
        return 'complaint'
    if needs_admin(text):
        return 'request'
    if re.search(r'\b(вызови|вызовите|вызвать|пришли|пришлите) мастера\b', text):
        return 'request'
    padded_text = ' ' + text + ' '
    if any(' ' + phrase + ' ' in padded_text for phrase in request_phrases):
        return 'request'
    # Вопрос №12 «Кому оставить заявку ...?» не является просьбой о ремонте.
    if ' оставить заявку ' in padded_text and ' кому оставить заявку ' not in padded_text:
        return 'request'
    if find_answer(message) is not None:
        return 'question'
    return 'unknown'


def get_response(message):
    if message.strip().lower() == '/report':
        return build_report(CATEGORIES)

    case_id = uuid4().hex
    record(case_id, "received")
    if not message.strip():
        record(case_id, "finished", "unknown", "clarification_requested")
        return 'Сообщение пустое. Напишите вопрос или введите /exit.'
    if len(message) > 2000:
        record(case_id, "finished", "unknown", "clarification_requested")
        return 'Сообщение слишком длинное. Сократите его до 2000 символов.'

    category = classify(message)
    notice = ''
    answer = find_answer(message) if category == 'question' else None
    if category == 'unknown':
        record(case_id, "openrouter_requested")
        decision = choose(message)
        if decision is None:
            record(case_id, 'openrouter_failed', 'unknown', 'error')
            notice = 'Нейросеть недоступна. '
        else:
            category, answer = decision
    record(case_id, 'classified', category)
    result = 'answered'
    if category in ('request', 'complaint'):
        try:
            number = tickets.register(CATEGORIES[category], message)
        except sqlite3.Error:
            result = 'error'
            answer = 'Записать обращение не удалось. Обратитесь к администратору.'
        else:
            result = 'ticket_saved'
            answer = f'Учебная заявка №{number} сохранена. Статус: {tickets.STATUS}.'
    elif category == 'unknown':
        result = 'clarification_requested'
        answer = ('Не знаю ответа по имеющейся базе. Уточните вопрос об интернете '
                  'в общежитии или обратитесь к администратору.')
    record(case_id, 'finished', category, result)
    return f'[{CATEGORIES[category]}] {notice}{answer}'

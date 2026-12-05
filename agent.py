"""Простая классификация по правилам и осторожный поиск по базе."""

import re
import sqlite3
import tickets
from uuid import uuid4
from event_log import record
from difflib import SequenceMatcher

from router import choose
from knowledge_base import KNOWLEDGE_BASE


CATEGORIES = {
    'question': 'Вопрос по базе знаний',
    'request': 'Заявка',
    'complaint': 'Жалоба',
    'unknown': 'Непонятно или вне темы',
}


def normalize(text):
    """Убираем различия в регистре, букве ё и знаках препинания."""
    text = text.lower().replace('ё', 'е')
    text = text.replace('wi-fi', 'wifi').replace('wi fi', 'wifi')
    return ' '.join(re.findall(r'\w+', text))


def find_answer(message):
    """Возвращаем ответ только при достаточно близком совпадении."""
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
    return None


def classify(message):
    text = normalize(message)
    # Жалоба имеет приоритет перед заявкой, а заявка - перед вопросом.
    complaint_phrases = ('жалоба', 'пожаловаться', 'жалуюсь', 'недоволен',
                         'недовольна', 'безобразие')
    request_phrases = ('оставить заявку', 'оставьте заявку', 'создай заявку',
                       'создать заявку', 'зарегистрируй заявку',
                       'зарегистрировать заявку', 'прошу починить',
                       'вызовите мастера')
    words = set(text.split())
    if re.search(r'\b(искрит|искрится|дымится|задымилась|оголенный провод|запах гари|пахнет гарью|бьет током)\b', text):
        return 'request'
    if words.intersection(complaint_phrases):
        return 'complaint'
    if re.search(r'\b(вызови|вызовите|вызвать|пришли|пришлите) мастера\b', text):
        return 'request'
    padded_text = ' ' + text + ' '
    if any(' ' + phrase + ' ' in padded_text for phrase in request_phrases):
        # Вопрос из базы о том, кому оставить заявку, остаётся вопросом.
        if find_answer(message) is not None:
            return 'question'
        return 'request'
    if find_answer(message) is not None:
        return 'question'
    return 'unknown'


def get_response(message):
    case_id = uuid4().hex
    record(case_id, "received")
    if not message.strip():
        record(case_id, "finished", "unknown", "clarification_requested")
        return 'Сообщение пустое. Напишите вопрос или введите /exit.'
    if message.strip().lower() == '/report':
        record(case_id, "finished", "unknown", "error")
        return 'Команда /report пока не реализована.'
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

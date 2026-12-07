"""Проверки поиска и классификации. Запуск: python3 -m unittest -v."""
import sqlite3
import unittest
from unittest.mock import patch

import event_log
from agent import classify, find_answer, get_response
from knowledge_base import KNOWLEDGE_BASE


@patch.dict('os.environ', {'OPENROUTER_API_KEY': ''})
class AgentTests(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch('tickets.DB_PATH', Path(folder.name) / 'queue.sqlite3')
        log = patch('event_log.LOG_PATH', Path(folder.name) / 'events.jsonl')
        log.start()
        self.addCleanup(log.stop)
        db.start()
        self.addCleanup(db.stop)

    def test_all_questions(self):
        for item in KNOWLEDGE_BASE:
            with self.subTest(question=item['question']):
                self.assertEqual(classify(item['question']), 'question')
                self.assertEqual(find_answer(item['question']), item['answer'])

    def test_normalization(self):
        item = KNOWLEDGE_BASE[0]
        self.assertEqual(find_answer('  ' + item['question'].upper() + '!!!'), item['answer'])

    def test_small_rephrasing(self):
        self.assertEqual(find_answer('Можно ли установить свой роутер в комнате?'), KNOWLEDGE_BASE[12]['answer'])

    def test_unrelated(self):
        for text in ('Как приготовить борщ?', 'Кто выиграл чемпионат мира?'):
            with self.subTest(text=text):
                self.assertEqual(classify(text), 'unknown')
                self.assertIn('Не знаю', get_response(text))

    def test_ambiguous(self):
        self.assertIsNone(find_answer('Не работает Wi-Fi'))

    def test_request(self):
        self.assertEqual(classify('Создай заявку: не работает интернет'), 'request')
        self.assertIn('ожидает сотрудника', get_response('Создай заявку'))

    def test_complaint_priority(self):
        self.assertEqual(classify('Хочу пожаловаться. Создай заявку'), 'complaint')
        self.assertIn('ожидает сотрудника', get_response('Жалоба'))

    def test_empty(self):
        self.assertIn('пустое', get_response('   '))

    def test_long(self):
        self.assertIn('слишком длинное', get_response('а' * 2001))

    def test_symbols(self):
        self.assertEqual(classify('🙂 !!!'), 'unknown')

    def test_report_without_log(self):
        self.assertIn('Журнал ещё не создан', get_response('/report'))
        self.assertFalse(event_log.LOG_PATH.exists())

    def test_report_empty_log(self):
        event_log.LOG_PATH.touch()
        self.assertIn('нет завершённых обращений', get_response('/report'))
        self.assertEqual(event_log.LOG_PATH.read_bytes(), b'')

    def test_report_counts_each_finished_case_once(self):
        get_response(KNOWLEDGE_BASE[0]['question'])
        get_response('Вызовите мастера в комнате 111')
        get_response('Жалуюсь: интернет часто пропадает')
        get_response('Как приготовить борщ?')
        with patch('tickets.register', side_effect=sqlite3.OperationalError):
            get_response('Создай заявку')
        event_log.record('duplicate', 'finished', 'unknown', 'error')
        event_log.record('duplicate', 'finished', 'question', 'answered')
        event_log.record('unfinished', 'received')
        before = event_log.LOG_PATH.read_bytes()

        with patch('agent.choose') as choose_model:
            report = get_response('/report')
        choose_model.assert_not_called()
        self.assertEqual(report.splitlines(), [
            'Обработано обращений: 6',
            'Бот ответил: 2',
            'Заявка сохранена: 2',
            'Запрошено уточнение: 1',
            'Ошибка обработки: 1',
            '',
            'По категориям:',
            'Вопрос по базе знаний: 2',
            'Заявка: 2',
            'Жалоба: 1',
            'Непонятно или вне темы: 1',
        ])
        self.assertEqual(event_log.LOG_PATH.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()

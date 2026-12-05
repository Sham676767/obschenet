"""Проверки поиска и классификации. Запуск: python3 -m unittest -v."""
import unittest
from unittest.mock import patch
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

    def test_report(self):
        self.assertIn('пока не реализована', get_response('/report'))


if __name__ == '__main__':
    unittest.main()

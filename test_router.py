import io
import json
import os
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from agent import get_response
from knowledge_base import KNOWLEDGE_BASE
import router


@patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-fixture', 'OPENROUTER_MODEL': 'test'})
class RouterTests(unittest.TestCase):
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

    def test_api_contract(self):
        data = {'choices': [{'finish_reason': 'stop', 'message': {'content': '13'}}]}
        with patch('router.urlopen', return_value=io.BytesIO(json.dumps(data).encode())) as send:
            self.assertEqual(router.request_choice('Свой маршрутизатор разрешён?'), '13')
            self.assertEqual(json.loads(send.call_args.args[0].data)['model'], 'test')

    def test_decisions(self):
        for choice, expected in [('13', KNOWLEDGE_BASE[12]['answer']),
                                 ('complaint', '[Жалоба]'), ('request', '[Заявка]'),
                                 ('unknown', 'Уточните'), ('200', 'Нейросеть недоступна')]:
            with self.subTest(choice=choice), patch('router.subprocess.run') as run:
                run.return_value.stdout = choice
                # Формулировка без ключевых слов, чтобы проверить именно выбор модели.
                self.assertIn(expected, get_response('Разрешено ли своё сетевое оборудование в общаге?'))
                run.assert_called_once()

    def test_service_failure_then_next_question(self):
        with patch('router.subprocess.run', side_effect=subprocess.CalledProcessError(1, 'worker')):
            self.assertIn('Нейросеть недоступна', get_response('Непонятная проблема'))
            self.assertIn(KNOWLEDGE_BASE[0]['answer'], get_response(KNOWLEDGE_BASE[0]['question']))

    def test_missing_key(self):
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': ''}), patch('router.subprocess.run') as run:
            self.assertIn('Нейросеть недоступна', get_response('Непонятная проблема'))
            run.assert_not_called()

    def test_deadline(self):
        real_run = subprocess.run

        def delayed_worker(args, **kwargs):
            return real_run([sys.executable, '-c', 'import time; time.sleep(20)'], **kwargs)

        with patch('router.subprocess.run', side_effect=delayed_worker):
            start = time.monotonic()
            self.assertIn('Нейросеть недоступна', get_response('Непонятная проблема'))
            self.assertLess(time.monotonic() - start, 15)

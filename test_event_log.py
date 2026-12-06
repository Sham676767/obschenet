import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from agent import get_response
from knowledge_base import KNOWLEDGE_BASE


class EventLogTests(unittest.TestCase):
    def test_outcomes(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'events.jsonl'
            with patch('event_log.LOG_PATH', log), patch('tickets.DB_PATH', Path(folder) / 'queue.db'), patch('agent.choose', return_value=None):
                get_response(KNOWLEDGE_BASE[0]['question'])
                get_response('Вызовите мастера в комнате 111')
                get_response('Демонстрационное сообщение')
                with patch('tickets.register', side_effect=sqlite3.OperationalError):
                    get_response('Создай заявку')
            cases = {}
            for line in log.read_text(encoding='utf-8').splitlines():
                event = json.loads(line)
                self.assertEqual(set(event), {'case_id', 'timestamp', 'activity', 'category', 'result', 'prev_hash','hash'})
                cases.setdefault(event['case_id'], []).append(event)
            self.assertEqual(len(cases), 4)
            self.assertEqual([events[-1]['result'] for events in cases.values()],
                             ['answered', 'ticket_saved', 'clarification_requested', 'error'])
            for events in cases.values():
                self.assertEqual(events[0]['activity'], 'received')
                self.assertEqual(events[-1]['activity'], 'finished')
                times = [datetime.fromisoformat(e['timestamp']) for e in events]
                self.assertEqual(times, sorted(times))
            failed = list(cases.values())[2]
            self.assertEqual([e['activity'] for e in failed], [
                'received', 'openrouter_requested', 'openrouter_failed', 'classified', 'finished'])
            self.assertNotIn('комнате 111', log.read_text(encoding='utf-8'))

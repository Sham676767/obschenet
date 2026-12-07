import csv
import json
import tempfile
import unittest
from pathlib import Path
from subprocess import run
from sys import executable

from export_events import read_events, transition_stats, write_csv


class EventExportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.journal = Path(folder.name) / 'events.jsonl'
        self.output = Path(folder.name) / 'events.csv'

    def test_interleaved_cases_and_exact_csv_fields(self):
        fixtures = [
            ('a', 'classified', 2),
            ('b', 'received', 10),
            ('a', 'received', 0),
            ('c', 'received', 11),
            ('b', 'classified', 14),
            ('a', 'finished', 3),
            ('b', 'finished', 15),
        ]
        entries = [
            dict(case_id=case_id, activity=activity,
                 timestamp=f'2026-12-07T10:00:{second:02d}+00:00',
                 category='question', result=None, hash='unused')
            for case_id, activity, second in fixtures
        ]
        original = ''.join(json.dumps(entry) + '\n' for entry in entries)
        self.journal.write_text(original, encoding='utf-8')
        events = read_events(self.journal)
        write_csv(self.output, events)

        with self.output.open(encoding='utf-8', newline='') as file:
            reader = csv.DictReader(file)
            self.assertEqual(reader.fieldnames, ['case_id', 'activity', 'timestamp'])
            self.assertEqual(list(reader), [
                {key: entry[key] for key in ('case_id', 'activity', 'timestamp')}
                for entry in entries
            ])
        self.assertEqual(self.journal.read_text(encoding='utf-8'), original)
        self.assertEqual(transition_stats(events), [
            ('received', 'classified', 2, 3.0),
            ('classified', 'finished', 2, 1.0),
        ])

    def test_empty_log_has_header_and_no_transitions(self):
        self.journal.touch()
        events = read_events(self.journal)
        write_csv(self.output, events)
        self.assertEqual(self.output.read_text(encoding='utf-8'), 'case_id,activity,timestamp\n')
        self.assertEqual(transition_stats(events), [])

    def test_cli_rejects_bad_data_and_preserves_input(self):
        self.journal.write_text('broken test JSON\n', encoding='utf-8')
        script = Path(__file__).with_name('export_events.py')
        for destination, expected in (
            (self.output, 'в строке 1'),
            (self.journal, 'Выберите отдельный файл'),
        ):
            with self.subTest(destination=destination):
                result = run([executable, str(script), '--input', str(self.journal),
                              '--output', str(destination)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn(expected, result.stderr)
                self.assertEqual(self.journal.read_text(encoding='utf-8'), 'broken test JSON\n')
        self.assertFalse(self.output.exists())

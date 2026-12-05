"""Журнал этапов обработки: одна строка JSON на событие."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

LOG_PATH = Path(__file__).with_name('events.jsonl')


def record(case_id, activity, category=None, result=None):
    event = {
        'case_id': case_id,
        'timestamp': datetime.now(timezone.utc).isoformat(timespec='microseconds'),
        'activity': activity,
        'category': category,
        'result': result,
    }
    try:
        with LOG_PATH.open('a', encoding='utf-8') as file:
            file.write(json.dumps(event, ensure_ascii=False) + '\n')
    except OSError:
        print('Не удалось записать событие журнала.', file=sys.stderr)

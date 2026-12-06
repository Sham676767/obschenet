"""Журнал этапов обработки: одна строка JSON на событие."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
LOG_PATH = Path(__file__).with_name('events.jsonl')


def record(case_id, activity, category=None, result=None):
    event = {
        'case_id': case_id,
        'timestamp': datetime.now(timezone.utc).isoformat(timespec='microseconds'),
        'activity': activity,
        'category': category,
        'result': result,
    }
    event['prev_hash'] = '0'
    if LOG_PATH.exists():
        with open(LOG_PATH, encoding ='utf-8') as file:
            LOG_FILE = file.readlines()
        if LOG_FILE:
            previous_event = json.loads(LOG_FILE[-1])
            event['prev_hash']= previous_event['hash']
    text= json.dumps(event)
    data = text.encode('utf-8')
    digest = sha256(data).hexdigest()
    event['hash']=digest
    try:
        with LOG_PATH.open('a', encoding='utf-8') as file:
            file.write(json.dumps(event, ensure_ascii=False) + '\n')
    except OSError:
        print('Не удалось записать событие журнала.', file=sys.stderr)

from event_log import LOG_PATH
from hashlib import sha256
import json
expected_hash='0'
with open(LOG_PATH, encoding='utf-8') as file:
    LOG_FILE = file.readlines()
for number , line in enumerate(LOG_FILE,start=1):
    text=json.loads(line)
    if text['prev_hash'] == expected_hash:
        expected_hash=text['hash']
    else:
        print('ошибка в номере строки',number)
        raise SystemExit(1)
    saved_hash = text.pop('hash')
    tex= json.dumps(text)
    data = tex.encode('utf-8')
    digest = sha256(data).hexdigest()
    if digest != saved_hash:
        print('ошибка в номере строки', number)
        raise SystemExit(1)






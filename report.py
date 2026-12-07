"""Сводка по итоговым записям журнала."""

import json
from collections import Counter

import event_log


def build_report():
    """Возвращает сводку по последнему событию finished каждого обращения."""
    case_results = {}
    try:
        with event_log.LOG_PATH.open(encoding='utf-8') as journal:
            for line in journal:
                if not line.strip():
                    continue
                event = json.loads(line)
                if event['activity'] == 'finished':
                    case_results[event['case_id']] = event['result']
        counts = Counter(case_results.values())
    except FileNotFoundError:
        return 'Журнал ещё не создан. Сводка появится после первого обращения.'
    except (OSError, ValueError, KeyError, TypeError):
        return 'Не удалось прочитать журнал событий.'

    if not case_results:
        return 'В журнале пока нет завершённых обращений.'

    return '\n'.join((
        f'Обработано обращений: {len(case_results)}',
        f'Бот ответил: {counts["answered"]}',
        f'Заявка сохранена: {counts["ticket_saved"]}',
        f'Запрошено уточнение: {counts["clarification_requested"]}',
        f'Ошибка обработки: {counts["error"]}',
    ))

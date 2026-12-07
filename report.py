"""Сводка по итоговым записям журнала."""

import json
from collections import Counter

import event_log


def build_report(category_labels):
    """Возвращает сводку по последнему событию finished каждого обращения."""
    case_outcomes = {}
    try:
        with event_log.LOG_PATH.open(encoding='utf-8') as journal:
            for line in journal:
                if not line.strip():
                    continue
                event = json.loads(line)
                if event['activity'] == 'finished':
                    case_outcomes[event['case_id']] = (event['category'], event['result'])
        category_counts = Counter(category for category, _ in case_outcomes.values())
        result_counts = Counter(result for _, result in case_outcomes.values())
    except FileNotFoundError:
        return 'Журнал ещё не создан. Сводка появится после первого обращения.'
    except (OSError, ValueError, KeyError, TypeError):
        return 'Не удалось прочитать журнал событий.'

    if not case_outcomes:
        return 'В журнале пока нет завершённых обращений.'

    lines = [
        f'Обработано обращений: {len(case_outcomes)}',
        f'Бот ответил: {result_counts["answered"]}',
        f'Заявка сохранена: {result_counts["ticket_saved"]}',
        f'Запрошено уточнение: {result_counts["clarification_requested"]}',
        f'Ошибка обработки: {result_counts["error"]}',
        '',
        'По категориям:',
    ]
    for category, label in category_labels.items():
        lines.append(f'{label}: {category_counts[category]}')
    return '\n'.join(lines)

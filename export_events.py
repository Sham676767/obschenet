"""Выгрузка событий в CSV и расчёт времени между этапами."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from event_log import LOG_PATH


CSV_FIELDS = ('case_id', 'activity', 'timestamp')


def read_events(path):
    events = []
    with path.open(encoding='utf-8') as journal:
        for number, line in enumerate(journal, start=1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                row = {field: entry[field] for field in CSV_FIELDS}
                if not all(isinstance(value, str) and value.strip() for value in row.values()):
                    raise ValueError('Ожидались непустые строки.')
                timestamp = datetime.fromisoformat(row['timestamp'])
                if timestamp.utcoffset() is None:
                    raise ValueError('Ожидалась отметка времени с часовым поясом.')
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f'Некорректная запись журнала в строке {number}.') from error
            events.append((row, timestamp))
    return events


def transition_stats(events):
    cases = defaultdict(list)
    for row, timestamp in events:
        cases[row['case_id']].append((timestamp, row['activity']))

    durations = defaultdict(list)
    for steps in cases.values():
        steps.sort(key=lambda step: step[0])
        for (start, previous), (end, current) in zip(steps, steps[1:]):
            durations[previous, current].append((end - start).total_seconds())

    stats = []
    for (previous, current), seconds in durations.items():
        stats.append((previous, current, len(seconds), sum(seconds) / len(seconds)))
    return sorted(stats, key=lambda row: (-row[3], row[0], row[1]))


def write_csv(path, events):
    with path.open('w', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(row for row, _ in events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=LOG_PATH, help='Исходный журнал JSONL')
    parser.add_argument('--output', type=Path, default=Path('events.csv'), help='Файл для выгрузки CSV')
    args = parser.parse_args()

    try:
        if args.input.resolve() == args.output.resolve() or (
            args.input.exists() and args.output.exists() and args.input.samefile(args.output)
        ):
            raise ValueError('Выберите отдельный файл для CSV, чтобы сохранить исходный журнал.')
        events = read_events(args.input)
        stats = transition_stats(events)
        write_csv(args.output, events)
    except FileNotFoundError as error:
        parser.exit(1, f'Не найден файл или папка: {error.filename}\n')
    except (OSError, ValueError) as error:
        parser.exit(1, f'Выгрузка не выполнена: {error}\n')

    print(f'Выгружено событий: {len(events)}. Файл: {args.output}')
    if not stats:
        print('В журнале пока нет переходов между этапами одного обращения.')
        return

    for previous, current, count, average in stats:
        label = 'Самый долгий в среднем: ' if average == stats[0][3] else ''
        print(f'{label}{previous} -> {current}: {average * 1000:.3f} мс, наблюдений: {count}')


if __name__ == '__main__':
    main()

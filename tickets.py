"""Локальная учебная очередь. Запуск модуля показывает заявки сотруднику."""
from contextlib import closing
from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).with_name('tickets.sqlite3')
STATUS = 'ожидает сотрудника'


def register(category, message):
    with closing(sqlite3.connect(DB_PATH, timeout=1)) as db:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL,
                message TEXT NOT NULL, status TEXT NOT NULL)""")
            cursor = db.execute(
                'INSERT INTO tickets(category,message,status) VALUES (?,?,?)',
                (category, message, STATUS))
            number = cursor.lastrowid
    return number


def show_queue():
    if not DB_PATH.exists():
        print('Очередь пуста.')
        return
    with closing(sqlite3.connect(DB_PATH)) as db:
        for number, category, message, status in db.execute(
                'SELECT id, category, message, status FROM tickets ORDER BY id'):
            print(f'№{number} | {category} | {status} | {message}')


if __name__ == '__main__':
    show_queue()

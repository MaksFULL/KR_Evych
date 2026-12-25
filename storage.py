"""Правила обліку партій та журналу операцій."""
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import json
import sqlite3

ROOT = Path(__file__).resolve().parent
FIELDS = ('name', 'place', 'qty', 'unit', 'kind', 'due', 'lead')


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def validate(item):
    if type(item) is not dict or set(item) != set(FIELDS):
        raise Problem(422, 'Перевірте склад полів.')
    name = item['name']
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise Problem(422, 'Введіть назву до 80 символів.')
    if not name.strip().isprintable():
        raise Problem(422, 'Недопустимий символ у назві.')
    if item['place'] not in ('Холодильник', 'Морозильник', 'Комора'):
        raise Problem(422, 'Оберіть місце зберігання.')
    if item['unit'] not in ('шт.', 'г', 'мл') or item['kind'] not in ('use', 'best'):
        raise Problem(422, 'Перевірте одиницю та тип дати.')
    for key, low, high in [('qty', 1, 99999), ('lead', 0, 30)]:
        num = item[key]
        if type(num) is not int or not low <= num <= high:
            raise Problem(422, f'Поле {key} має бути цілим від {low} до {high}.')
    try:
        day = date.fromisoformat(item['due'])
        if day.isoformat() != item['due'] or not 1900 <= day.year <= 9999:
            raise ValueError
    except (ValueError, TypeError):
        raise Problem(422, 'Укажіть дійсну дату від 1900 року.')
    return (name.strip(), *(item[k] for k in FIELDS[1:]))


def connect(path):
    db = sqlite3.connect(path, timeout=3)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def init(path, demo=False):
    with closing(connect(path)) as db, db:
        db.executescript((ROOT/'schema.sql').read_text(encoding='utf8'))
        if demo and not db.execute('SELECT 1 FROM lots').fetchone():
            for name, place, qty, unit, kind, days, lead in [
                ('Сир кисломолочний', 'Холодильник', 200, 'г', 'use', -1, 1),
                ('Молоко', 'Холодильник', 900, 'мл', 'use', 0, 2),
                ('Йогурт грецький', 'Холодильник', 2, 'шт.', 'use', 1, 2),
                ('Хліб житній', 'Комора', 1, 'шт.', 'best', 2, 2),
                ('Молоко', 'Холодильник', 900, 'мл', 'use', 5, 2),
                ('Чорниця', 'Морозильник', 350, 'г', 'best', 35, 5)]:
                due = (date.today() + timedelta(days=days)).isoformat()
                save(db, None, dict(zip(FIELDS, (name, place, qty, unit, kind, due, lead))))


def save(db, ident, data):
    if ident is None:
        values = validate(data)
        sql = '''INSERT INTO lots(name,place,qty,unit,kind,due,lead)
                 VALUES(?,?,?,?,?,?,?)'''
        ident = db.execute(sql, values).lastrowid
        action = 'add'
    else:
        old = db.execute('SELECT * FROM lots WHERE id=?', (ident,)).fetchone()
        if old is None:
            raise Problem(404, 'Партію не знайдено.')
        rev = data.get('rev')
        if type(rev) is not int or rev != old['rev']:
            raise Problem(409, 'Версія змінилася. Відкрийте запис знову.')
        action = data.get('action')
        active = old['state'] == 'active'
        if action == 'edit' and active and set(data) == {'rev','action','item'}:
            values = validate(data['item'])
            db.execute('''UPDATE lots SET name=?,place=?,qty=?,unit=?,
                kind=?,due=?,lead=?,rev=rev+1 WHERE id=?''', (*values, ident))
        elif set(data) == {'rev','action'} and (
                (active and action in ('used','waste')) or
                (not active and action == 'restore')):
            state = 'active' if action == 'restore' else action
            db.execute('UPDATE lots SET state=?,rev=rev+1 WHERE id=?', (state, ident))
        else:
            raise Problem(422, 'Недопустима дія для стану партії.')
    row = dict(db.execute('SELECT * FROM lots WHERE id=?', (ident,)).fetchone())
    snapshot = json.dumps(row, ensure_ascii=False)
    db.execute('''INSERT INTO events(lot_id,rev,action,snapshot)
                  VALUES(?,?,?,?)''', (ident, row['rev'], action, snapshot))
    return row


def change(path, ident, data):
    if not isinstance(data, dict):
        raise Problem(422, 'Потрібен об’єкт JSON.')
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        return save(db, ident, data)


def inventory(path):
    with closing(connect(path)) as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM lots ORDER BY state,due,id')
        lots = [dict(r) for r in rows]
        events = db.execute('SELECT * FROM events ORDER BY id DESC LIMIT 100')
        return dict(lots=lots, events=[dict(e, snapshot=json.loads(e['snapshot']))
                                       for e in events])

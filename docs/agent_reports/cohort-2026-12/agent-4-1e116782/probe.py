"""Disposable S1-A schema inventory and startup controls; run with PYTHONPATH=."""
import concurrent.futures
import json
import sqlite3
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.store import SQLiteMemoryStore
from arion.state.store import SQLiteStorage

CONNECT = sqlite3.connect


def snapshot(path):
    with CONNECT(path) as conn:
        return conn.execute('SELECT id, description, version FROM goals').fetchall()


def legacy(path):
    with CONNECT(path) as conn:
        conn.executescript("CREATE TABLE goals (id TEXT PRIMARY KEY, description TEXT);"
                           "INSERT INTO goals VALUES ('control', 'preserve me');")


def main(root):
    current = root / 'current.db'
    for cls in (SQLiteStorage, SQLiteCognitiveStore, SQLiteMemoryStore):
        with CONNECT(current) as conn:
            before = set(conn.execute('SELECT name FROM sqlite_master'))
        cls(current).close()
        with CONNECT(current) as conn:
            rows = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master "
                                "WHERE name NOT LIKE 'sqlite_%' ORDER BY tbl_name,type DESC,name").fetchall()
            print(cls.__name__)
            for kind, name, table, sql in rows:
                if (name,) not in before:
                    if kind == 'table':
                        pk = [r[1] for r in sorted(conn.execute(f'PRAGMA table_info({name})'), key=lambda r: r[5]) if r[5]]
                        print('TABLE', name, 'PK', pk)
                        for _, idx, unique, origin, _ in conn.execute(f'PRAGMA index_list({name})'):
                            if unique and origin == 'u':
                                print('  UNIQUE', [r[2] for r in conn.execute(f'PRAGMA index_info({idx})')])
                    else:
                        print(' ', ' '.join(sql.split()))
        cls(current).close()
        with CONNECT(current) as conn:
            assert rows == conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master "
                                        "WHERE name NOT LIKE 'sqlite_%' ORDER BY tbl_name,type DESC,name").fetchall()
    print('PASS current-schema repeated opens (all three adapters; schema equality)')

    serial = root / 'serial.db'
    legacy(serial)
    for _ in range(2):
        SQLiteStorage(serial).close()
        assert snapshot(serial) == [('control', 'preserve me', 1)]
    print('PASS single opener and repeated open preserve legacy sentinel')

    interrupted = root / 'interrupted.db'
    legacy(interrupted)
    connections = []

    def deny_second(*args, **kwargs):
        conn = CONNECT(*args, **kwargs)
        connections.append(conn)
        alters = 0

        def authorize(action, db, table, *_):
            nonlocal alters
            if action == sqlite3.SQLITE_ALTER_TABLE and table == 'goals':
                alters += 1
                if alters == 2:
                    return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        conn.set_authorizer(authorize)
        return conn

    with patch('arion.state.store.sqlite3.connect', deny_second):
        try:
            SQLiteStorage(interrupted)
        except sqlite3.DatabaseError as exc:
            assert 'not authorized' in str(exc)
        else:
            raise AssertionError('second ALTER should fail')
    for conn in connections:
        conn.close()
    assert snapshot(interrupted) == [('control', 'preserve me', 1)]
    with CONNECT(interrupted) as conn:
        assert 'strategy' not in [r[1] for r in conn.execute('PRAGMA table_info(goals)')]
    SQLiteStorage(interrupted).close()
    assert snapshot(interrupted) == [('control', 'preserve me', 1)]
    with CONNECT(interrupted) as conn:
        assert 'strategy' in [r[1] for r in conn.execute('PRAGMA table_info(goals)')]
    print('PASS injected denial on second ALTER leaves first committed; reopen completes and preserves sentinel')

    race = root / 'race.db'
    legacy(race)
    with CONNECT(race) as conn:
        conn.execute('PRAGMA journal_mode=WAL').fetchall()
    barrier = threading.Barrier(2)
    original = SQLiteStorage._migrate_goals

    def synchronized(store):
        # Pause before the first ALTER executes: both inspected the old schema.
        store._conn.set_trace_callback(lambda sql: barrier.wait(timeout=10)
                                      if sql.startswith('ALTER TABLE goals ADD COLUMN version') else None)
        try:
            original(store)
        except Exception:
            store.close()
            raise
        finally:
            try:
                store._conn.set_trace_callback(None)
            except sqlite3.ProgrammingError:
                pass

    def open_one():
        try:
            SQLiteStorage(race).close()
            return 'opened'
        except sqlite3.OperationalError as exc:
            return str(exc)

    with patch.object(SQLiteStorage, '_migrate_goals', synchronized):
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            outcomes = sorted(pool.map(lambda _: open_one(), range(2)))
    assert outcomes == ['duplicate column name: version', 'opened'], json.dumps(outcomes)
    SQLiteStorage(race).close()
    assert snapshot(race) == [('control', 'preserve me', 1)]
    print('PASS synchronized race detection and reopen row preservation:', outcomes)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as dirname:
        main(Path(dirname))

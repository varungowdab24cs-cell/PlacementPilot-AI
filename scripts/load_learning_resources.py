"""Explicit opt-in loading into an EXISTING SQLite database; preview by default."""
import argparse
import os
from pathlib import Path
import sqlite3

from sqlalchemy import create_engine


def load_database(database, *, apply=False, loader=None):
    path = Path(database).expanduser()
    if not path.is_absolute():
        raise ValueError('Use an explicit absolute database path')
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError('Destination must be an existing SQLite file')
    # SQLite URI mode prevents accidental creation. Preview cannot write even
    # if its implementation changes. No init_db/startup or real .env is used.
    mode = 'rw' if apply else 'ro'
    engine = create_engine('sqlite://', creator=lambda: sqlite3.connect(
        path.as_uri() + f'?mode={mode}', uri=True))
    previous = os.environ.get('DATABASE_URL')
    os.environ['DATABASE_URL'] = f'sqlite:///{path.as_posix()}'
    try:
        if loader is None:
            from scripts.topic_learning_resources import load_resources as loader

        with engine.connect() as connection:
            if apply:
                connection.exec_driver_sql('BEGIN IMMEDIATE')
            report = loader(connection, apply=apply)
            if apply:
                connection.commit()
            return report
    finally:
        engine.dispose()
        if previous is None:
            os.environ.pop('DATABASE_URL', None)
        else:
            os.environ['DATABASE_URL'] = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        print(('Applied: ' if args.apply else 'Preview only: ') + str(load_database(args.database, apply=args.apply)))
    except ValueError as exc:
        parser.exit(1, f'Loading refused: {exc}\n')
    except Exception:
        parser.exit(1, 'Loading failed; transaction rolled back. Check the destination schema and permissions.\n')


if __name__ == '__main__':
    main()

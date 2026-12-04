"""Read-only curated MCQ preflight; never imports application settings or engines."""
import argparse
import json
from pathlib import Path
import sqlite3

from scripts.demo_dataset import questions


def validate_database(database):
    path = Path(database).expanduser().resolve()
    if not path.is_file():
        raise ValueError('Database is missing. Create a NEW database explicitly with scripts.create_demo_database --destination ABSOLUTE_PATH.')
    expected = {row['dataset_id']: row for row in questions()}
    try:
        with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            subjects = db.execute('SELECT name FROM subjects').fetchall()
            topics = db.execute('SELECT s.name,t.name FROM topics t JOIN subjects s ON s.id=t.subject_id').fetchall()
            manifest = db.execute('SELECT dataset_id,question_id FROM demo_dataset_manifest').fetchall()
            rows = db.execute('SELECT q.id,s.name,t.name,q.prompt,q.options,q.correct_answer,q.explanation,q.difficulty,q.estimated_solving_time_seconds,q.question_type,q.is_sample FROM questions q JOIN topics t ON t.id=q.topic_id JOIN subjects s ON s.id=t.subject_id').fetchall()
            if (sorted(subjects) != sorted({(r['subject'],) for r in expected.values()}) or
                    sorted(topics) != sorted({(r['subject'],r['topic']) for r in expected.values()}) or
                    len(manifest) != len(expected) or len(rows) != len(expected) or
                    len({m[1] for m in manifest}) != len(expected) or
                    {m[0] for m in manifest} != set(expected) or
                    db.execute('SELECT count(*) FROM topics').fetchone()[0] != len(topics) or
                    db.execute('SELECT count(*) FROM questions').fetchone()[0] != len(rows)):
                raise ValueError('Catalog coverage or manifest differs from the curated dataset.')
            by_id = {r[0]: r[1:] for r in rows}
            for identifier, question_id in manifest:
                r = expected[identifier]
                actual = by_id.get(question_id)
                wanted = (r['subject'],r['topic'],r['prompt'],r['options'],r['correct_answer'],r['explanation'],r['difficulty'],r['estimated_solving_time_seconds'],'mcq',1)
                if actual is None or (actual[:3] + (json.loads(actual[3]),) + actual[4:]) != wanted:
                    raise ValueError('A manifest question differs from the curated dataset.')
            return path, dict(subjects=len(subjects),topics=len(topics),questions=len(rows),manifest=len(manifest))
    except (sqlite3.Error, json.JSONDecodeError, TypeError):
        raise ValueError('Database schema or catalog is invalid. Choose a newly created curated demo database; existing data has not been changed.') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    args = parser.parse_args()
    try:
        path, counts = validate_database(args.database)
    except ValueError as exc:
        parser.exit(1, f'Rehearsal validation failed: {exc}\n')
    print(f'Validated database: {path}')
    print('Catalog: ' + ', '.join(f'{key}={value}' for key,value in counts.items()))


if __name__ == '__main__':
    main()

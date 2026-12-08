"""Read-only curated MCQ preflight; never imports application settings or engines."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from scripts.demo_dataset import questions


def validate_database(database, *, curriculum=False):
    path = Path(database).expanduser().resolve()
    if not path.is_file():
        raise ValueError('Database is missing. Create a NEW database explicitly with scripts.create_demo_database --destination ABSOLUTE_PATH.')
    if curriculum:
        from scripts.curriculum_dataset import PREREQUISITES, benchmark_forms, curriculum_questions
        catalog = curriculum_questions()
    else:
        catalog = questions()
    expected = {row['dataset_id']: row for row in catalog}
    try:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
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
            if curriculum:
                links = db.execute(
                    "SELECT topic.name, prerequisite.name FROM topics AS topic "
                    "JOIN topics AS prerequisite ON topic.prerequisite_topic_id = prerequisite.id"
                ).fetchall()
                if dict(links) != PREREQUISITES:
                    raise ValueError("Curriculum prerequisites differ from the curated catalog.")
                stored_forms = {}
                for phase, dataset_id in db.execute(
                    "SELECT form.phase, manifest.dataset_id FROM curriculum_benchmark_forms AS form "
                    "JOIN assessment_questions AS questions ON questions.assessment_id = form.assessment_id "
                    "JOIN demo_dataset_manifest AS manifest ON manifest.question_id = questions.question_id"
                ):
                    stored_forms.setdefault(phase, set()).add(dataset_id)
                if stored_forms != {phase: set(ids) for phase, ids in benchmark_forms(catalog).items()}:
                    raise ValueError("The curriculum benchmark or reassessment differs from the curated forms.")
            return path, dict(subjects=len(subjects),topics=len(topics),questions=len(rows),manifest=len(manifest))
    except (sqlite3.Error, json.JSONDecodeError, TypeError):
        raise ValueError('Database schema or catalog is invalid. Choose a newly created curated demo database; existing data has not been changed.') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--curriculum', action='store_true')
    args = parser.parse_args()
    try:
        path, counts = validate_database(args.database, curriculum=args.curriculum)
    except ValueError as exc:
        parser.exit(1, f'Rehearsal validation failed: {exc}\n')
    print(f'Validated database: {path}')
    print('Catalog: ' + ', '.join(f'{key}={value}' for key,value in counts.items()))


if __name__ == '__main__':
    main()

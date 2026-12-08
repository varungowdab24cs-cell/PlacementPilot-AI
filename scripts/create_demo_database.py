"""Create a NEW demo database; never import the application database module."""
import argparse
import os
from pathlib import Path
import sqlite3

from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from scripts.demo_dataset import questions


def create_demo_database(destination):
    return _create_database(destination, questions())


def _create_database(destination, rows, *, prerequisites=None, benchmark_forms=None):
    destination = Path(destination).expanduser()
    if not destination.is_absolute():
        raise ValueError("Use an explicit absolute destination path")
    destination = destination.resolve()
    settings = {**dotenv_values(Path(__file__).resolve().parents[1] / '.env'), **os.environ}
    configured = make_url(settings.get('DATABASE_URL', 'sqlite:///./placementpilot.db'))
    protected = Path(__file__).resolve().parents[1] / 'placementpilot.db'
    if configured.drivername.startswith('sqlite') and configured.database:
        protected_configured = Path(configured.database).resolve()
    else:
        protected_configured = protected
    if destination in (protected.resolve(), protected_configured):
        raise ValueError("Refusing the application database destination")
    if destination.exists() or any(Path(str(destination)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise ValueError("Destination already exists; choose a new filename")
    if not destination.parent.is_dir():
        raise ValueError("Destination parent directory must already exist")
    # O_EXCL closes the check/create race. A failed setup is retained for
    # inspection and is never silently deleted or reused.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    engine = create_engine(f"sqlite:///{destination.as_posix()}")
    previous_url = os.environ.get('DATABASE_URL')
    os.environ['DATABASE_URL'] = str(engine.url)
    try:
        # Destination is resolved/reserved before any application import.
        from backend.app.models import Assessment, Base, Question, Subject, Topic
        from backend.app.models.entities import CurriculumBenchmarkForm
        with engine.connect() as connection:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
            Base.metadata.create_all(connection)
            connection.exec_driver_sql('CREATE TABLE demo_dataset_manifest (dataset_id TEXT PRIMARY KEY, question_id INTEGER NOT NULL UNIQUE REFERENCES questions(id))')
            with Session(bind=connection) as session:
                topics = {}
                subjects = {}
                seeded = {}
                for row in rows:
                    subject, topic = row['subject'], row['topic']
                    if subject not in subjects:
                        subjects[subject] = Subject(name=subject)
                        session.add(subjects[subject]); session.flush()
                    if (subject, topic) not in topics:
                        topics[subject, topic] = Topic(subject_id=subjects[subject].id, name=topic)
                        session.add(topics[subject, topic]); session.flush()
                    values = {key: row[key] for key in ('prompt','options','correct_answer','explanation','difficulty','estimated_solving_time_seconds')}
                    question = Question(topic_id=topics[subject,topic].id, question_type='mcq', is_sample=True, **values)
                    session.add(question); session.flush()
                    connection.exec_driver_sql('INSERT INTO demo_dataset_manifest VALUES (?, ?)', (row['dataset_id'], question.id))
                    seeded[row["dataset_id"]] = question
                if prerequisites:
                    by_name = {topic.name: topic for topic in topics.values()}
                    for name, prerequisite in prerequisites.items():
                        by_name[name].prerequisite_topic_id = by_name[prerequisite].id
                for phase, identifiers in (benchmark_forms or {}).items():
                    assessment = Assessment(
                        title=f"Curriculum {phase}",
                        questions=[seeded[identifier] for identifier in identifiers],
                    )
                    session.add(CurriculumBenchmarkForm(phase=phase, assessment=assessment))
                session.flush()
            from scripts.topic_learning_resources import load_resources
            load_resources(connection, apply=True)
            from scripts.coding_problem_dataset import load_problems
            load_problems(connection, apply=True)
            connection.commit()
    finally:
        engine.dispose()
        if previous_url is None:
            os.environ.pop('DATABASE_URL', None)
        else:
            os.environ['DATABASE_URL'] = previous_url
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    try:
        path = create_demo_database(args.destination)
    except Exception:
        parser.exit(1, 'Demo creation failed. Check the absolute destination and choose a new file; existing files are never replaced.\n')
    from scripts.coding_problem_dataset import problems
    print(f'Created {path}: 72 questions, 6 topics, 12 learning links, {len(problems())} coding problems, no student history.')


if __name__ == '__main__':
    main()

import hashlib
import sqlite3

import pytest

from scripts.create_demo_database import create_demo_database
from scripts.validate_demo_database import validate_database


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_saved_activity_is_allowed_and_validation_is_read_only(tmp_path):
    path = create_demo_database(tmp_path / 'valid.db')
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE synthetic_saved_activity (value TEXT)")
        db.execute("INSERT INTO synthetic_saved_activity VALUES ('preserved')")
    before = digest(path)
    resolved, counts = validate_database(path)
    assert resolved == path.resolve()
    assert counts == dict(subjects=3, topics=6, questions=72, manifest=72)
    assert digest(path) == before


def test_missing_database_is_not_created(tmp_path):
    path = tmp_path / 'missing.db'
    with pytest.raises(ValueError, match='missing'):
        validate_database(path)
    assert not path.exists()


@pytest.mark.parametrize('mutation', [
    'extra_question',
    "INSERT INTO subjects (name) VALUES ('Adaptive Subject synthetic')",
    "UPDATE questions SET prompt='Adaptive question?' WHERE id=1",
    "DELETE FROM demo_dataset_manifest WHERE question_id=1",
    "INSERT INTO topics (subject_id,name) VALUES (1,'Adaptive Topic synthetic')",
])
def test_catalog_changes_are_rejected_without_writes(tmp_path, mutation):
    path = create_demo_database(tmp_path / 'invalid.db')
    with sqlite3.connect(path) as db:
        # Raw fixtures supply required timestamp defaults explicitly via existing rows.
        if mutation.startswith('INSERT INTO subjects'):
            mutation = "INSERT INTO subjects (name,created_at,updated_at) SELECT 'Adaptive Subject synthetic',created_at,updated_at FROM subjects LIMIT 1"
        elif mutation.startswith('INSERT INTO topics'):
            mutation = "INSERT INTO topics (subject_id,name,created_at,updated_at) SELECT subject_id,'Adaptive Topic synthetic',created_at,updated_at FROM topics LIMIT 1"
        if mutation == 'extra_question':
            columns = ','.join(row[1] for row in db.execute('PRAGMA table_info(questions)') if row[1] != 'id')
            mutation = f'INSERT INTO questions ({columns}) SELECT {columns} FROM questions LIMIT 1'
        db.execute(mutation)
    before = digest(path)
    with pytest.raises(ValueError):
        validate_database(path)
    assert digest(path) == before

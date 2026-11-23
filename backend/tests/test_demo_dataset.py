import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from scripts.demo_dataset import questions, validate
from scripts.create_demo_database import create_demo_database


def test_dataset_coverage():
    validate(questions())


def test_creation_and_refusal(tmp_path, monkeypatch):
    sentinel = tmp_path / 'application.db'
    with sqlite3.connect(sentinel) as connection:
        connection.execute('CREATE TABLE sentinel (value INTEGER)')
    digest = hashlib.sha256(sentinel.read_bytes()).digest()
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{sentinel.as_posix()}')
    with pytest.raises(ValueError):
        create_demo_database(sentinel)
    assert hashlib.sha256(sentinel.read_bytes()).digest() == digest
    target = create_demo_database(tmp_path / 'demo.db')
    before = target.read_bytes()
    with pytest.raises(ValueError):
        create_demo_database(target)
    assert target.read_bytes() == before
    with sqlite3.connect(target) as connection:
        assert connection.execute('SELECT count(*) FROM questions').fetchone()[0] == 72
        assert connection.execute('SELECT count(*) FROM demo_dataset_manifest').fetchone()[0] == 72
        assert connection.execute('SELECT count(*) FROM students').fetchone()[0] == 0
        coverage = connection.execute('SELECT topic_id,difficulty,count(*) FROM questions GROUP BY topic_id,difficulty').fetchall()
        assert len(coverage) == 18 and all(row[2] == 4 for row in coverage)


def test_curated_safe_api_and_submission(tmp_path):
    from backend.app.main import app
    from backend.app.database import get_db
    from backend.app.core.security import create_access_token
    from backend.app.models import Student
    target = create_demo_database(tmp_path / 'api-demo.db')
    engine = create_engine(f'sqlite:///{target.as_posix()}', connect_args={'check_same_thread': False})
    with Session(engine) as db:
        student = Student(full_name='Synthetic demo student', email='demo@example.com', password_hash='unused')
        db.add(student); db.commit()
        headers = {'Authorization': f'Bearer {create_access_token(student.id)}'}
    def database():
        with Session(engine, autoflush=False) as db:
            yield db
    try:
        with TestClient(app) as client:
            app.dependency_overrides[get_db] = database
            catalog = client.get('/questions').json()
            assert len(catalog) == 72
            assert all('correct_answer' not in q and 'explanation' not in q for q in catalog)
            chosen = catalog[:4]
            assessment = client.post('/assessments', json={'title':'Curated check','question_ids':[q['id'] for q in chosen]}).json()
            started = client.post(f"/assessments/{assessment['id']}/start", headers=headers).json()
            assert all('correct_answer' not in q and 'explanation' not in q for q in started['questions'])
            keys = {q['prompt']:q['correct_answer'] for q in questions()}
            result = client.post(f"/assessments/{started['attempt_id']}/submit", headers=headers,
                                 json={'answers':[{'question_id':q['id'],'selected_answer':keys[q['prompt']],'time_taken_seconds':5} for q in chosen]})
            assert result.status_code == 200 and result.json()['score'] == 100
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()

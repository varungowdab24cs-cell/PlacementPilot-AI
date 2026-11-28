import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.security import create_access_token
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Student
from scripts.create_demo_database import create_demo_database
from scripts.load_learning_resources import load_database
from scripts.topic_learning_resources import resources


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_dataset_and_demo_coverage(tmp_path):
    rows = resources()
    assert len(rows) == 12
    assert len({r['dataset_id'] for r in rows}) == 12
    path = create_demo_database(tmp_path / 'demo.db')
    with sqlite3.connect(path) as db:
        coverage = db.execute("SELECT s.name,t.name,count(*) FROM resources r JOIN topics t ON t.id=r.topic_id JOIN subjects s ON s.id=t.subject_id WHERE r.resource_type='learning_link' GROUP BY s.name,t.name").fetchall()
        assert {(s, t) for s, t, _ in coverage} == {(r['subject'], r['topic']) for r in rows}
        assert all(n == 2 for _, _, n in coverage)
        assert db.execute('SELECT count(*) FROM assessment_attempts').fetchone()[0] == 0


def test_preview_apply_idempotence_and_conflict(tmp_path):
    path = create_demo_database(tmp_path / 'existing.db')
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM resources WHERE resource_type='learning_link'")
    before = digest(path)
    assert load_database(path)['insert'] == 12
    assert digest(path) == before
    assert load_database(path, apply=True)['insert'] == 12
    loaded = digest(path)
    assert load_database(path, apply=True) == dict(insert=0, unchanged=12, add_columns=[])
    assert digest(path) == loaded
    with sqlite3.connect(path) as db:
        db.execute("UPDATE resources SET topic_id=(SELECT id FROM topics WHERE name='Stacks') WHERE title='For loops and range'")
    conflict = digest(path)
    with pytest.raises(ValueError, match='Conflicting resource'):
        load_database(path, apply=True)
    assert digest(path) == conflict


def test_missing_mapping_is_atomic_and_no_new_destination(tmp_path):
    path = create_demo_database(tmp_path / 'existing.db')
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM resources WHERE resource_type='learning_link'")
        db.execute("UPDATE topics SET name='Another topic' WHERE name='Ratios'")
    before = digest(path)
    with pytest.raises(ValueError, match='Missing or ambiguous'):
        load_database(path, apply=True)
    assert digest(path) == before
    with pytest.raises(FileNotFoundError):
        load_database(tmp_path / 'missing.db', apply=True)
    assert not (tmp_path / 'missing.db').exists()


def test_old_schema_upgrade_preserves_unrelated_data(tmp_path):
    path = create_demo_database(tmp_path / 'old.db')
    with sqlite3.connect(path) as db:
        db.execute('DELETE FROM resources')
        db.execute('ALTER TABLE resources DROP COLUMN provider')
        db.execute('ALTER TABLE resources DROP COLUMN verified_on')
        db.execute("INSERT INTO resources(title,resource_type,description,prerequisite_topic_ids,recommended_company_categories,is_external) VALUES ('User notes','notes','Keep me','[]','[]',0)")
        before_questions = db.execute('SELECT * FROM questions').fetchall()
        before_notes = db.execute("SELECT * FROM resources WHERE title='User notes'").fetchone()
    before = digest(path)
    assert load_database(path)['add_columns'] == ['provider', 'verified_on']
    assert digest(path) == before
    assert load_database(path, apply=True)['insert'] == 12
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT * FROM questions').fetchall() == before_questions
        assert db.execute("SELECT * FROM resources WHERE title='User notes'").fetchone() == before_notes + (None, None)


@pytest.fixture
def demo_client(tmp_path):
    path = create_demo_database(tmp_path / 'api.db')
    engine = create_engine(f'sqlite:///{path.as_posix()}', connect_args={'check_same_thread': False})
    with Session(engine) as db:
        student = Student(full_name='Synthetic learner', email='links@example.com', password_hash='unused')
        db.add(student)
        db.commit()
        headers = {'Authorization': f'Bearer {create_access_token(student.id)}'}
    def database():
        with Session(engine) as db:
            yield db
    try:
        with TestClient(app) as client:
            app.dependency_overrides[get_db] = database
            yield client, headers, path
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_safe_read_contract_auth_and_no_side_effects(demo_client):
    client, headers, path = demo_client
    before = digest(path)
    with sqlite3.connect(path) as db:
        topics = db.execute('SELECT id,name FROM topics').fetchall()
    for topic_id, name in topics:
        response = client.get(f'/topics/{topic_id}/resources', headers=headers)
        assert response.status_code == 200
        assert len(response.json()) == 2
        for row in response.json():
            assert row['topic_id'] == topic_id and row['topic_name'] == name
            assert set(row) == {'id','subject_id','subject_name','topic_id','topic_name','title','provider','url','resource_type','description','verified_on'}
            assert row['resource_type'] == 'learning_link'
    assert client.get('/topics/999999/resources', headers=headers).status_code == 404
    assert client.get(f'/topics/{topics[0][0]}/resources').status_code == 401
    assert client.post(f'/topics/{topics[0][0]}/resources', headers=headers, json={}).status_code == 405
    coding = client.get('/dsa/problems').json()
    assert len(coding) == 14
    assert {row['platform'] for row in coding} == {'leetcode', 'codechef'}
    assert all(row['id'] not in {link['id'] for link in response.json()} for row in coding)
    assert digest(path) == before


@pytest.mark.parametrize('url', ['javascript:alert(1)', 'data:text/html,hello', 'file:///private', 'https://user:secret@example.com', 'https://example.com/\nunsafe'])
def test_unsafe_persisted_destination_rejected(demo_client, url):
    client, headers, path = demo_client
    with sqlite3.connect(path) as db:
        topic = db.execute('SELECT topic_id FROM resources LIMIT 1').fetchone()[0]
        db.execute('UPDATE resources SET url=? WHERE topic_id=?', (url, topic))
    response = client.get(f'/topics/{topic}/resources', headers=headers)
    assert response.status_code == 409
    assert url not in response.text


def test_empty_topic_and_links_do_not_replace_mcq_recommendations(demo_client):
    client, headers, path = demo_client
    with sqlite3.connect(path) as db:
        topic = db.execute("SELECT id FROM topics WHERE name='Loops'").fetchone()[0]
        ids = [r[0] for r in db.execute('SELECT id FROM questions WHERE topic_id=? LIMIT 4', (topic,))]
    assessment = client.post('/assessments', json={'title':'Link journey', 'question_ids':ids}).json()
    attempt = client.post(f"/assessments/{assessment['id']}/start", headers=headers).json()
    submitted = client.post(f"/assessments/{attempt['attempt_id']}/submit", headers=headers, json={'answers':[]})
    assert submitted.status_code == 200
    learning_path = client.get('/adaptive/learning-path', headers=headers).json()
    assert learning_path['items'] and all(item['activity_type'] == 'practice' for item in learning_path['items'])
    with sqlite3.connect(path) as db:
        db.execute('DELETE FROM resources WHERE topic_id=?', (topic,))
    assert client.get(f'/topics/{topic}/resources', headers=headers).json() == []

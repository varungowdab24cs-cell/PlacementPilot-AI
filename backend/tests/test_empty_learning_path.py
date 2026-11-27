"""Empty-focus lifecycle regressions driven by real scored submissions."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.models import (
    AssessmentAttempt, LearningPath, LearningPathItem, PracticeRecord,
    Question, Subject, Topic,
)
from backend.app.services.mastery import recalculate_student_mastery
from scripts.demo_dataset import questions


@pytest.fixture
def journey():
    with SessionLocal() as db:
        subjects, topics, ids = {}, {}, []
        for row in questions():
            if row['subject'] not in subjects:
                subjects[row['subject']] = Subject(name=row['subject'])
                db.add(subjects[row['subject']]); db.flush()
            key = row['subject'], row['topic']
            if key not in topics:
                topics[key] = Topic(subject_id=subjects[row['subject']].id, name=row['topic'])
                db.add(topics[key]); db.flush()
            q = Question(topic_id=topics[key].id, question_type='mcq', **{
                name: row[name] for name in ('prompt', 'options', 'correct_answer', 'explanation',
                                            'difficulty', 'estimated_solving_time_seconds')})
            db.add(q); db.flush()
            if q.difficulty == 'easy':
                ids.append(q.id)
        db.commit()
    with TestClient(app) as client:
        headers = []
        for name in ('owner', 'other'):
            account = {'full_name': 'Synthetic '+name, 'email': name+'@empty-path.example',
                       'password': 'synthetic-test-password'}
            assert client.post('/auth/register', json=account).status_code == 201
            token = client.post('/auth/login', json={k: account[k] for k in ('email', 'password')}).json()['access_token']
            headers.append({'Authorization': 'Bearer '+token})
        definition = client.post('/assessments', json={'title': 'Six-topic benchmark', 'question_ids': ids}).json()['id']
        yield client, headers[0], headers[1], definition


def finish(client, headers, started, correct=True):
    with SessionLocal() as db:
        keys = {q.id: q.correct_answer for q in db.scalars(select(Question)).all()}
    payload = {'answers': [{'question_id': q['id'], 'selected_answer': keys[q['id']] if correct
                           else next(o for o in q['options'] if o != keys[q['id']])}
                          for q in started['questions']]}
    response = client.post(f"/assessments/{started['attempt_id']}/submit", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json(), payload


def benchmark(client, headers, definition, correct=True):
    response = client.post(f'/assessments/{definition}/start', headers=headers)
    assert response.status_code == 200
    return finish(client, headers, response.json(), correct)


def test_empty_recommendations_retire_paths_preserve_history_and_recover(journey):
    client, owner, other, definition = journey
    assert client.get('/adaptive/learning-path', headers=owner).status_code == 404
    first, _ = benchmark(client, owner, definition)
    path = client.get('/adaptive/learning-path', headers=owner).json()
    assert len(path['items']) == 6
    assert all(i['difficulty'] == 'medium' for i in path['items'])
    completed = client.post(f"/adaptive/learning-path/items/{path['items'][0]['id']}/start", headers=owner).json()
    practice_result, practice_payload = finish(client, owner, completed)
    pending_item = path['items'][1]['id']
    pending = client.post(f'/adaptive/learning-path/items/{pending_item}/start', headers=owner).json()
    second, payload = benchmark(client, owner, definition)
    assert client.get('/adaptive/recommendations', headers=owner).json() == []
    mastery = client.get('/adaptive/mastery', headers=owner).json()
    assert mastery['classified_topics'] == 6 and mastery['overall_score'] == 100
    with SessionLocal() as db:
        assert db.get(LearningPath, path['id']).status == 'superseded'
        assert db.scalar(select(func.count()).select_from(LearningPath).where(LearningPath.status == 'active')) == 0
        assert db.get(LearningPathItem, path['items'][0]['id']).status == 'completed'
        assert db.get(AssessmentAttempt, pending['attempt_id']).completed_at is None
        assert db.scalar(select(func.count()).select_from(PracticeRecord)) == 1
        student_id = db.get(AssessmentAttempt, second['attempt_id']).student_id
        count = db.scalar(select(func.count()).select_from(LearningPath))
        recalculate_student_mastery(db, student_id)
        recalculate_student_mastery(db, student_id)
        assert db.scalar(select(func.count()).select_from(LearningPath)) == count
    empty = client.get('/adaptive/learning-path', headers=owner)
    assert empty.status_code == 404 and empty.json()['detail'].startswith('No current recommended focus')
    # Newly available/unassessed catalog content must not become a mastery claim.
    with SessionLocal() as db:
        subject = db.scalar(select(Subject))
        topic = Topic(subject_id=subject.id, name='Unassessed synthetic topic')
        db.add(topic); db.flush()
        db.add(Question(topic_id=topic.id, prompt='Synthetic?', question_type='mcq', difficulty='easy',
                        options=['A', 'B'], correct_answer='A', estimated_solving_time_seconds=30))
        db.commit()
    assert client.get('/adaptive/mastery', headers=owner).json()['available_topics'] == 7
    assert 'mastered' not in client.get('/adaptive/learning-path', headers=owner).json()['detail'].lower()
    assert client.get('/adaptive/learning-path', headers=other).json()['detail'].startswith('Complete a benchmark')
    assert client.get(f"/assessments/attempts/{pending['attempt_id']}", headers=owner).status_code == 409
    assert client.post(f'/adaptive/learning-path/items/{pending_item}/start', headers=owner).status_code == 409
    assert client.post(f'/adaptive/learning-path/items/{pending_item}/start', headers=other).status_code == 404
    assert client.post(f"/assessments/{pending['attempt_id']}/submit", headers=owner,
                       json={'answers': []}).status_code == 409
    for result in (first, second, practice_result):
        url = f"/assessments/attempts/{result['attempt_id']}/result"
        assert client.get(url, headers=owner).json() == result
        assert client.get(url, headers=other).status_code == 404
    assert len(client.get('/assessments/history', headers=owner).json()) == 3
    payload['answers'].reverse()
    assert client.post(f"/assessments/{second['attempt_id']}/submit", headers=owner, json=payload).json() == second
    assert client.post(f"/assessments/{practice_result['attempt_id']}/submit", headers=owner,
                       json=practice_payload).json() == practice_result
    later, _ = benchmark(client, owner, definition, correct=False)
    new_path = client.get('/adaptive/learning-path', headers=owner).json()
    assert new_path['id'] != path['id'] and new_path['items']
    assert client.get('/adaptive/recommendations', headers=owner).json()


def test_practice_recalculation_can_retire_last_focus(journey):
    client, owner, _, definition = journey
    benchmark(client, owner, definition)
    path = client.get('/adaptive/learning-path', headers=owner).json()
    # Each topic's second genuine attempt is its matching path practice.
    for item in path['items']:
        started = client.post(f"/adaptive/learning-path/items/{item['id']}/start", headers=owner)
        assert started.status_code == 200
        finish(client, owner, started.json())
    assert client.get('/adaptive/recommendations', headers=owner).json() == []
    with SessionLocal() as db:
        assert db.get(LearningPath, path['id']).status == 'superseded'
        assert db.scalar(select(func.count()).select_from(PracticeRecord)) == 6


def test_retirement_rolls_back_with_failed_submission(journey, monkeypatch):
    from backend.app.routers import assessments
    client, owner, _, definition = journey
    benchmark(client, owner, definition)
    path = client.get('/adaptive/learning-path', headers=owner).json()
    started = client.post(f'/assessments/{definition}/start', headers=owner).json()
    original = assessments.recalculate_student_mastery

    def fail_after_retirement(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError('Synthetic failure after retirement')

    with monkeypatch.context() as patch:
        patch.setattr(assessments, 'recalculate_student_mastery', fail_after_retirement)
        with SessionLocal() as db:
            keys = {q.id: q.correct_answer for q in db.scalars(select(Question)).all()}
        payload = {'answers': [{'question_id': q['id'], 'selected_answer': keys[q['id']]}
                               for q in started['questions']]}
        assert client.post(f"/assessments/{started['attempt_id']}/submit", headers=owner, json=payload).status_code == 503
    with SessionLocal() as db:
        assert db.get(LearningPath, path['id']).status == 'active'
        assert db.get(AssessmentAttempt, started['attempt_id']).completed_at is None
    assert client.get('/adaptive/recommendations', headers=owner).json()
    finish(client, owner, started)
    assert client.get('/adaptive/recommendations', headers=owner).json() == []
    with SessionLocal() as db:
        assert db.get(LearningPath, path['id']).status == 'superseded'

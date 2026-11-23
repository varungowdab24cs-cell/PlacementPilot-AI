from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.database import SessionLocal, get_db
from backend.app.main import app
from backend.app.models import (Assessment, AssessmentAttempt, LearningPath, LearningPathItem,
    MasteryHistory, PracticeRecord, Question, RecommendationHistory, StudentAnswer, TopicMastery)
from backend.app.models.entities import PathPracticeAttempt
from backend.tests.test_assessment_recovery import attempt_data
from backend.tests.test_path_practice import activity, start, payload


def counts():
    with SessionLocal() as db:
        return tuple(db.scalar(select(func.count()).select_from(model)) for model in (
            Assessment, AssessmentAttempt, PathPracticeAttempt, StudentAnswer, PracticeRecord,
            MasteryHistory, TopicMastery, RecommendationHistory, LearningPath, LearningPathItem))


def path_item(client, data):
    response = client.get('/adaptive/learning-path', headers=data['headers'])
    assert response.status_code == 200
    return next(item for item in response.json()['items'] if item['id'] == data['item']['id'])


def test_start_discover_resume_complete_and_review_without_read_side_effects(activity):
    data = activity
    with TestClient(app) as client:
        item = path_item(client, data)
        assert item['practice_state'] == 'not_started' and item['attempt_id'] is None
        begun = start(client, data).json()
        before = counts()
        item = path_item(client, data)
        assert item['practice_state'] == 'in_progress' and item['attempt_id'] == begun['attempt_id']
        assert item['result_attempt_id'] is None
        url = f"/assessments/attempts/{item['attempt_id']}"
        for _ in range(2):
            resumed = client.get(url, headers=data['headers'])
            assert resumed.status_code == 200
            safe = resumed.json()
            assert safe['attempt_id'] == begun['attempt_id'] and safe['questions'] == begun['questions']
            assert safe['learning_path_item_id'] == item['id'] and safe['status'] == 'in_progress'
            assert safe['completed_at'] is None
            assert not any('correct_answer' in q or 'explanation' in q for q in safe['questions'])
        assert counts() == before
        assert start(client, data).json()['attempt_id'] == begun['attempt_id']
        assert counts() == before
        sent = client.post(f"/assessments/{begun['attempt_id']}/submit", headers=data['headers'], json=payload(begun))
        assert sent.status_code == 200
        item = path_item(client, data)
        assert item['practice_state'] == 'completed' and item['result_attempt_id'] == begun['attempt_id']
        after = counts()
        assert client.get(url, headers=data['headers']).json()['status'] == 'completed'
        assert client.get(url + '/result', headers=data['headers']).json() == sent.json()
        assert start(client, data).status_code == 409 and counts() == after


def test_missing_foreign_and_unauthenticated_attempts_are_not_disclosed(activity):
    data = activity
    with TestClient(app) as client:
        begun = start(client, data).json()
        url = f"/assessments/attempts/{begun['attempt_id']}"
        assert client.get(url, headers=data['other']).status_code == 404
        assert client.get('/assessments/attempts/999999', headers=data['headers']).status_code == 404
        assert client.get(url).status_code == 401
        assert client.get(url + '/result', headers=data['headers']).status_code == 409


@pytest.mark.parametrize('change', ['superseded', 'empty', 'mismatched'])
def test_unresumable_saved_content_is_not_replaced(activity, change):
    data = activity
    with TestClient(app) as client:
        begun = start(client, data).json()
        with SessionLocal() as db:
            item = db.get(LearningPathItem, data['item']['id'])
            if change == 'superseded':
                db.get(LearningPath, item.learning_path_id).status = 'superseded'
            elif change == 'empty':
                saved_assessment = db.get(AssessmentAttempt, begun['attempt_id']).assessment
                saved_assessment.questions.clear()
            else:
                item.difficulty = 'hard'
            db.commit()
        before = counts()
        assert client.get(f"/assessments/attempts/{begun['attempt_id']}", headers=data['headers']).status_code == 409
        assert start(client, data).status_code == 409
        assert counts() == before


def test_concurrent_launch_uses_one_linked_attempt(activity):
    data = activity
    before = counts()
    barrier = Barrier(2)
    def separate_db():
        with SessionLocal() as db:
            db.connection()
            barrier.wait(timeout=10)
            yield db
    with TestClient(app) as client:
        app.dependency_overrides[get_db] = separate_db
        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                responses = [f.result(timeout=20) for f in [workers.submit(start, client, data) for _ in range(2)]]
            assert [r.status_code for r in responses] == [200, 200]
            assert responses[0].json()['attempt_id'] == responses[1].json()['attempt_id']
        finally:
            app.dependency_overrides.pop(get_db)
    after = counts()
    assert after[:3] == tuple(n + 1 for n in before[:3])
    assert after[3:] == before[3:]


def test_catalog_additions_do_not_substitute_saved_questions(activity):
    data = activity
    with TestClient(app) as client:
        begun = start(client, data).json()
        with SessionLocal() as db:
            db.add(Question(topic_id=data['item']['topic_id'], prompt='New catalog question',
                            question_type='mcq', difficulty='medium', options=['A', 'B'],
                            correct_answer='A', estimated_solving_time_seconds=30))
            db.commit()
        before = counts()
        saved = client.get(f"/assessments/attempts/{begun['attempt_id']}", headers=data['headers']).json()
        assert saved['questions'] == begun['questions']
        assert start(client, data).json()['questions'] == begun['questions']
        assert counts() == before


def test_completed_attempt_remains_reviewable_after_path_superseded(activity):
    data = activity
    with TestClient(app) as client:
        begun = start(client, data).json()
        sent = client.post(f"/assessments/{begun['attempt_id']}/submit", headers=data['headers'], json=payload(begun))
        assert sent.status_code == 200
        with SessionLocal() as db:
            item = db.get(LearningPathItem, data['item']['id'])
            db.get(LearningPath, item.learning_path_id).status = 'superseded'
            db.commit()
        before = counts()
        url = f"/assessments/attempts/{begun['attempt_id']}"
        assert client.get(url, headers=data['headers']).json()['status'] == 'completed'
        assert client.get(url + '/result', headers=data['headers']).json() == sent.json()
        assert counts() == before

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.core.security import create_access_token
from backend.app.database import SessionLocal, engine, get_db
from backend.app.main import app
from backend.app.models import (
    Assessment, AssessmentAttempt, LearningPath, LearningPathItem, MasteryHistory,
    Question, RecommendationHistory, Student, StudentAnswer, Subject, Topic, TopicMastery,
)
from backend.app.routers import assessments


@pytest.fixture
def attempt_data():
    with SessionLocal() as db:
        student = Student(full_name="Synthetic student", email="recovery@example.com", password_hash="unused")
        other = Student(full_name="Other synthetic student", email="other@example.com", password_hash="unused")
        subject = Subject(name="Synthetic assessment subject")
        db.add_all([student, other, subject])
        db.flush()
        topic = Topic(subject_id=subject.id, name="Synthetic topic")
        db.add(topic)
        db.flush()
        questions = [Question(
            topic_id=topic.id, prompt=f"Synthetic question {index}?", question_type="mcq",
            difficulty="easy", options=["A", "B"], correct_answer="A",
            explanation="Synthetic explanation", estimated_solving_time_seconds=30,
        ) for index in range(2)]
        assessment = Assessment(title="Synthetic assessment", questions=questions)
        db.add(assessment)
        db.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
        other_headers = {"Authorization": f"Bearer {create_access_token(other.id)}"}
        assessment_id = assessment.id
    with TestClient(app) as client:
        response = client.post(f"/assessments/{assessment_id}/start", headers=headers)
    assert response.status_code == 200
    started = response.json()
    return {
        "id": started["attempt_id"], "headers": headers, "other": other_headers,
        "payload": {"answers": [{
            "question_id": question["id"], "selected_answer": "A" if index == 0 else "B",
            "time_taken_seconds": 7 + index,
        } for index, question in enumerate(started["questions"])]},
    }


def counts():
    with SessionLocal() as db:
        return tuple(db.scalar(select(func.count()).select_from(model)) for model in (
            StudentAnswer, TopicMastery, MasteryHistory, RecommendationHistory, LearningPath, LearningPathItem,
        ))


def submit(client, data, payload=None, headers=None):
    return client.post(f"/assessments/{data['id']}/submit", headers=headers or data["headers"],
                       json=data["payload"] if payload is None else payload)


def result(client, data, headers=None):
    return client.get(f"/assessments/attempts/{data['id']}/result", headers=headers or data["headers"])


def test_normal_submission_and_lost_response_recovery(attempt_data):
    data = attempt_data
    with TestClient(app) as client:
        submitted = submit(client, data)
        assert submitted.status_code == 200
        assert submitted.json()["score"] == 50
        assert counts() == (2, 1, 1, 1, 1, 1)
        # Ignore the original response as a client with a lost response would.
        recovered = result(client, data)
        assert recovered.status_code == 200
        assert recovered.json() == submitted.json()
        assert counts() == (2, 1, 1, 1, 1, 1)
    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, data["id"])
        assert attempt.completed_at is not None and attempt.score == 50
        mastery = db.scalar(select(TopicMastery))
        assert mastery.accuracy == 50 and mastery.assessment_count == 1


@pytest.mark.parametrize("after_adaptive_writes", [False, True])
def test_adaptive_failure_rolls_back_and_retry_succeeds(attempt_data, monkeypatch, after_adaptive_writes):
    data = attempt_data
    original = assessments.recalculate_student_mastery

    def fail(db, student_id, **kwargs):
        assert kwargs == {"commit": False}
        if after_adaptive_writes:
            original(db, student_id, **kwargs)
        raise RuntimeError("private internal failure must not reach the response")

    monkeypatch.setattr(assessments, "recalculate_student_mastery", fail)
    with TestClient(app) as client:
        response = submit(client, data)
        assert response.status_code == 503
        assert "private internal" not in response.text
        assert counts() == (0, 0, 0, 0, 0, 0)
        with SessionLocal() as db:
            attempt = db.get(AssessmentAttempt, data["id"])
            assert attempt.score is None and attempt.completed_at is None
        assert result(client, data).status_code == 409
        monkeypatch.setattr(assessments, "recalculate_student_mastery", original)
        assert submit(client, data).status_code == 200
        assert counts() == (2, 1, 1, 1, 1, 1)
        assert submit(client, data).status_code == 200
        assert counts() == (2, 1, 1, 1, 1, 1)


def test_normalized_retry_does_not_repeat_scoring_or_adaptation(attempt_data, monkeypatch):
    data = attempt_data
    with TestClient(app) as client:
        first = submit(client, data)
        assert first.status_code == 200
        before = counts()

        def forbidden(*args, **kwargs):
            pytest.fail("Completed retry attempted scoring or adaptive updates")

        monkeypatch.setattr(assessments, "answer_is_correct", forbidden)
        monkeypatch.setattr(assessments, "recalculate_student_mastery", forbidden)
        normalized = {"answers": [
            {**answer, "selected_answer": f"  {answer['selected_answer'].lower()}  "}
            for answer in reversed(data["payload"]["answers"])
        ]}
        retry = submit(client, data, normalized)
        assert retry.status_code == 200 and retry.json() == first.json()
        assert counts() == before


@pytest.mark.parametrize("change", ["answer", "timing", "missing"])
def test_conflicting_retry_cannot_overwrite(attempt_data, change):
    data = attempt_data
    with TestClient(app) as client:
        first = submit(client, data)
        payload = {"answers": [dict(answer) for answer in data["payload"]["answers"]]}
        if change == "answer":
            payload["answers"][0]["selected_answer"] = "B"
        elif change == "timing":
            payload["answers"][0]["time_taken_seconds"] += 1
        else:
            payload["answers"].pop()
        assert submit(client, data, payload).status_code == 409
        assert result(client, data).json() == first.json()
        assert counts() == (2, 1, 1, 1, 1, 1)


def test_owned_and_incomplete_result_boundaries(attempt_data):
    data = attempt_data
    with TestClient(app) as client:
        incomplete = result(client, data)
        assert incomplete.status_code == 409
        assert "correct_answer" not in incomplete.text and "explanation" not in incomplete.text
        assert result(client, data, data["other"]).status_code == 404
        assert submit(client, data, headers=data["other"]).status_code == 404
        assert client.get(f"/assessments/attempts/{data['id']}/result").status_code == 401
        assert submit(client, data).status_code == 200
        assert result(client, data, data["other"]).status_code == 404
        assert submit(client, data, headers=data["other"]).status_code == 404


@pytest.mark.parametrize("conflicting", [False, True])
def test_concurrent_submissions_use_separate_sqlite_connections(attempt_data, monkeypatch, conflicting):
    assert engine.dialect.name == "sqlite" and engine.url.database != ":memory:"
    data = attempt_data
    barrier = Barrier(2)
    connection_ids = set()
    lock = Lock()
    adaptive_calls = []
    original = assessments.recalculate_student_mastery

    def synchronized_db():
        with SessionLocal() as db:
            with lock:
                connection_ids.add(id(db.connection().connection.driver_connection))
            barrier.wait(timeout=10)
            yield db

    def recalculate(*args, **kwargs):
        adaptive_calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(assessments, "recalculate_student_mastery", recalculate)
    second_payload = {"answers": [dict(answer) for answer in data["payload"]["answers"]]}
    if conflicting:
        second_payload["answers"][0]["selected_answer"] = "B"
    with TestClient(app) as client:
        app.dependency_overrides[get_db] = synchronized_db
        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                futures = [workers.submit(submit, client, data, payload)
                           for payload in (data["payload"], second_payload)]
                responses = [future.result(timeout=20) for future in futures]
        finally:
            app.dependency_overrides.pop(get_db)
        assert sorted(response.status_code for response in responses) == ([200, 409] if conflicting else [200, 200])
        if not conflicting:
            assert responses[0].json() == responses[1].json()
    assert len(connection_ids) == 2
    assert adaptive_calls == [1]
    assert counts() == (2, 1, 1, 1, 1, 1)


def test_empty_submission_retry_is_idempotent(attempt_data):
    with TestClient(app) as client:
        first = submit(client, attempt_data, {"answers": []})
        assert first.status_code == 200 and first.json()["score"] == 0
        assert submit(client, attempt_data, {"answers": []}).json() == first.json()
        assert counts() == (0, 1, 1, 1, 1, 1)

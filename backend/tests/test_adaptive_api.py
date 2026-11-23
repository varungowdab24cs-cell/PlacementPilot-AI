from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.main import app


CATALOG_HEADERS = {"X-Catalog-Admin-Key": "synthetic-catalog-test-key"}


@pytest.fixture(autouse=True)
def configure_catalog_key(monkeypatch):
    monkeypatch.setattr(
        get_settings(), "catalog_admin_api_key", CATALOG_HEADERS["X-Catalog-Admin-Key"]
    )


def test_adaptive_endpoints_use_assessment_and_practice_history() -> None:
    with TestClient(app) as client:
        subject = client.post(
            "/subjects",
            headers=CATALOG_HEADERS,
            json={"name": f"Adaptive Subject {uuid4().hex}"},
        ).json()
        topic = client.post(
            "/topics",
            headers=CATALOG_HEADERS,
            json={"subject_id": subject["id"], "name": f"Adaptive Topic {uuid4().hex}"},
        ).json()
        question = client.post(
            "/questions",
            headers=CATALOG_HEADERS,
            json={
                "topic_id": topic["id"],
                "prompt": "Adaptive question?",
                "difficulty": "easy",
                "options": ["A", "B"],
                "correct_answer": "A",
                "explanation": "A is correct.",
                "estimated_solving_time_seconds": 30,
            },
        ).json()
        assessment = client.post(
            "/assessments",
            json={"title": "Adaptive assessment", "question_ids": [question["id"]]},
        ).json()
        email = f"{uuid4().hex}@example.com"
        client.post(
            "/auth/register",
            json={
                "full_name": "Adaptive Student",
                "email": email,
                "password": "adaptive-password",
            },
        )
        token = client.post(
            "/auth/login",
            json={"email": email, "password": "adaptive-password"},
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        attempt = client.post(
            f"/assessments/{assessment['id']}/start",
            headers=headers,
        ).json()
        submission = client.post(
            f"/assessments/{attempt['attempt_id']}/submit",
            headers=headers,
            json={
                "answers": [
                    {
                        "question_id": question["id"],
                        "selected_answer": "B",
                        "time_taken_seconds": 18,
                    }
                ]
            },
        )
        mastery = client.get("/adaptive/mastery/topics", headers=headers)
        recommendations = client.get("/adaptive/recommendations", headers=headers)
        path = client.get("/adaptive/learning-path", headers=headers)

    assert submission.status_code == 200
    topic_mastery = next(item for item in mastery.json() if item["topic_id"] == topic["id"])
    assert topic_mastery["mastery_score"] is None
    assert topic_mastery["mastery_level"] == "Insufficient data"
    assert topic_mastery["assessment_count"] == 1
    assert any(item["topic_id"] == topic["id"] for item in recommendations.json())
    assert path.status_code == 200

    path_item = next(
        item for item in path.json()["items"] if item["topic_id"] == topic["id"]
    )
    with TestClient(app) as client:
        practice_question = client.post('/questions', headers=CATALOG_HEADERS, json={
            'topic_id': topic['id'], 'prompt': 'Scored medium practice?', 'difficulty': 'medium',
            'options': ['A', 'B'], 'correct_answer': 'A', 'estimated_solving_time_seconds': 30,
        })
        assert practice_question.status_code == 201
        started = client.post(f"/adaptive/learning-path/items/{path_item['id']}/start", headers=headers)
        assert started.status_code == 200
        finished = client.post(f"/assessments/{started.json()['attempt_id']}/submit", headers=headers, json={
            'answers': [{'question_id': practice_question.json()['id'], 'selected_answer': 'A', 'time_taken_seconds': 5}],
        })
        assert finished.status_code == 200
        practice = client.post(
            "/adaptive/practice",
            headers=headers,
            json={
                "topic_id": topic["id"],
                "activity_type": "practice",
                "difficulty": "medium",
                "completed": True,
                "questions_completed": 1,
                "total_questions": 1,
            },
        )
        updated_path = client.get("/adaptive/learning-path", headers=headers)

    assert practice.status_code == 201
    assert practice.json()["mastery"]["practice_completion"] == 100
    assert updated_path.json()["completed_items"] >= 1

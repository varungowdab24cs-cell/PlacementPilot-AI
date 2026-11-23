from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import Settings, get_settings
from backend.app.core.dependencies import require_catalog_admin_key
from backend.app.core.security import create_access_token
from backend.app.database import SessionLocal, get_db
from backend.app.main import app
from backend.app.models import Question, Student, Subject, Topic

ADMIN_HEADERS = {"X-Catalog-Admin-Key": "synthetic-catalog-test-key"}
OPERATIONS = [
    (method, entity)
    for entity in ("subjects", "topics", "questions")
    for method in ("POST", "PATCH", "DELETE")
]


@pytest.fixture
def catalog(monkeypatch):
    monkeypatch.setattr(
        get_settings(), "catalog_admin_api_key", ADMIN_HEADERS["X-Catalog-Admin-Key"]
    )
    with SessionLocal() as db:
        subject = Subject(name=f"Synthetic catalog {uuid4().hex}")
        db.add(subject)
        db.flush()
        topic = Topic(subject_id=subject.id, name="Synthetic topic")
        db.add(topic)
        db.flush()
        question = Question(
            topic_id=topic.id, prompt="Which synthetic option?", question_type="mcq",
            difficulty="easy", options=["A", "B"], correct_answer="A",
            explanation="Synthetic explanation", estimated_solving_time_seconds=30,
        )
        student = Student(
            full_name="Synthetic student", email=f"{uuid4().hex}@example.com",
            password_hash="unused-synthetic-fixture",
        )
        db.add_all([question, student])
        db.commit()
        return {
            "subjects": subject.id, "topics": topic.id, "questions": question.id,
            "student_headers": {"Authorization": f"Bearer {create_access_token(student.id)}"},
        }


def snapshot():
    with SessionLocal() as db:
        return [
            [tuple(row) for row in db.execute(select(model.__table__).order_by(model.id))]
            for model in (Subject, Topic, Question)
        ]


def mutation(catalog, method, entity):
    path = f"/{entity}" if method == "POST" else f"/{entity}/{catalog[entity]}"
    if method == "DELETE":
        return path, None
    payload = {
        "subjects": {"name": f"Synthetic replacement {uuid4().hex}"},
        "topics": {"subject_id": catalog["subjects"], "name": "Replacement topic"},
        "questions": {
            "topic_id": catalog["topics"], "prompt": "Replacement prompt?",
            "difficulty": "easy", "options": ["A", "B"], "correct_answer": "A",
            "estimated_solving_time_seconds": 30,
        },
    }[entity]
    if method == "PATCH" and entity == "topics":
        payload.pop("subject_id")
    return path, payload


@pytest.mark.parametrize("method,entity", OPERATIONS)
@pytest.mark.parametrize("credential", ["missing", "incorrect", "student", "jwt_as_key"])
def test_catalog_mutations_reject_untrusted_credentials(catalog, method, entity, credential):
    path, payload = mutation(catalog, method, entity)
    headers = {
        "missing": {}, "incorrect": {"X-Catalog-Admin-Key": "incorrect"},
        "student": catalog["student_headers"],
        "jwt_as_key": {
            "X-Catalog-Admin-Key": catalog["student_headers"]["Authorization"].removeprefix("Bearer ")
        },
    }[credential]
    before = snapshot()

    def forbidden_database_dependency():
        pytest.fail("Unauthorized catalog request reached the database dependency")

    app.dependency_overrides[get_db] = forbidden_database_dependency
    try:
        with TestClient(app) as client:
            response = client.request(method, path, json=payload, headers=headers)
    finally:
        app.dependency_overrides.pop(get_db)
    assert response.status_code == 403
    assert response.json() == {"detail": "Catalog write access required"}
    assert snapshot() == before


@pytest.mark.parametrize("method,entity", OPERATIONS)
@pytest.mark.parametrize("configured_key", ["", "   "])
def test_disabled_catalog_fails_closed(catalog, monkeypatch, method, entity, configured_key):
    monkeypatch.setattr(get_settings(), "catalog_admin_api_key", configured_key)
    path, payload = mutation(catalog, method, entity)
    before = snapshot()
    with TestClient(app) as client:
        response = client.request(method, path, json=payload, headers=ADMIN_HEADERS)
    assert response.status_code == 503
    assert response.json() == {"detail": "Catalog writes are unavailable"}
    assert snapshot() == before


def test_missing_server_setting_has_no_working_default(monkeypatch):
    monkeypatch.delenv("CATALOG_ADMIN_API_KEY", raising=False)
    settings = Settings(_env_file=None, jwt_secret_key="synthetic-jwt-secret-32-characters")
    assert settings.catalog_admin_api_key == ""


@pytest.mark.parametrize("credential", ["missing", "incorrect", "student"])
def test_unauthorized_options_cannot_reveal_answer(catalog, credential):
    headers = {
        "missing": {}, "incorrect": {"X-Catalog-Admin-Key": "incorrect"},
        "student": catalog["student_headers"],
    }[credential]
    before = snapshot()
    with TestClient(app) as client:
        responses = [
            client.patch(f"/questions/{catalog['questions']}", headers=headers, json=payload)
            for payload in (
                {"options": ["A", "C"]}, {"options": ["B", "C"]},
                {"options": []}, {"options": None},
                {"options": ["A", "C"], "correct_answer": "B"},
            )
        ]
    assert all(r.status_code == 403 for r in responses)
    assert all(r.json() == {"detail": "Catalog write access required"} for r in responses)
    assert snapshot() == before


def test_authorized_maintenance_and_validation(catalog):
    with TestClient(app) as client:
        subject = client.post("/subjects", headers=ADMIN_HEADERS, json={"name": uuid4().hex})
        assert subject.status_code == 201
        topic = client.post("/topics", headers=ADMIN_HEADERS, json={
            "subject_id": subject.json()["id"], "name": "Maintenance topic",
        })
        assert topic.status_code == 201
        question = client.post("/questions", headers=ADMIN_HEADERS, json={
            "topic_id": topic.json()["id"], "prompt": "Maintenance prompt?",
            "difficulty": "easy", "options": ["A", "B"], "correct_answer": "A",
            "estimated_solving_time_seconds": 30,
        })
        assert question.status_code == 201
        qid = question.json()["id"]
        assert client.patch(f"/questions/{qid}", headers=ADMIN_HEADERS,
                            json={"options": ["B", "C"]}).status_code == 422
        assert client.patch(f"/questions/{qid}", headers=ADMIN_HEADERS,
                            json={"options": ["B", "C"], "correct_answer": "C"}).status_code == 200
        for entity, record, payload in (
            ("subjects", subject, {"description": "Updated subject"}),
            ("topics", topic, {"description": "Updated topic"}),
        ):
            assert client.patch(f"/{entity}/{record.json()['id']}", headers=ADMIN_HEADERS,
                                json=payload).status_code == 200
        for entity, record in (("questions", question), ("topics", topic), ("subjects", subject)):
            assert client.delete(f"/{entity}/{record.json()['id']}", headers=ADMIN_HEADERS).status_code == 204


def test_student_reads_and_assessment_workflow_need_no_catalog_key(catalog):
    headers = catalog["student_headers"]
    with TestClient(app) as client:
        for read_headers in ({}, headers):
            for path in ("/subjects", "/topics", "/questions", f"/questions/{catalog['questions']}"):
                response = client.get(path, headers=read_headers)
                assert response.status_code == 200
                rows = response.json() if isinstance(response.json(), list) else [response.json()]
                assert all("correct_answer" not in row and "explanation" not in row for row in rows)
        assessment = client.post("/assessments", headers=headers, json={
            "title": "Student benchmark", "question_ids": [catalog["questions"]],
        })
        assert assessment.status_code == 201
        started = client.post(f"/assessments/{assessment.json()['id']}/start", headers=headers)
        assert started.status_code == 200
        assert all("correct_answer" not in row and "explanation" not in row
                   for row in started.json()["questions"])
        assert started.json()["questions"][0]["prompt"] == "Which synthetic option?"
        submitted = client.post(f"/assessments/{started.json()['attempt_id']}/submit",
                                headers=headers, json={"answers": [{
                                    "question_id": catalog["questions"],
                                    "selected_answer": "A", "time_taken_seconds": 5,
                                }]})
        assert submitted.status_code == 200
        assert submitted.json()["score"] == 100


def test_mutation_inventory_has_no_unprotected_catalog_routes():
    operations = {
        (method.upper(), path)
        for path, methods in app.openapi()["paths"].items()
        if path.split("/")[1] in {"subjects", "topics", "questions"}
        for method in methods if method.upper() in {"POST", "PATCH", "PUT", "DELETE"}
    }
    assert operations == {
        (method, f"/{entity}" if method == "POST" else f"/{entity}/{{{identifier}_id}}")
        for entity, identifier in (("subjects", "subject"), ("topics", "topic"), ("questions", "question"))
        for method in ("POST", "PATCH", "DELETE")
    }
    for route in app.routes:
        if getattr(route, "path", "").split("/")[1:2] not in (["subjects"], ["topics"], ["questions"]):
            continue
        if route.methods.intersection({"POST", "PATCH", "PUT", "DELETE"}):
            assert route.dependant.dependencies[0].call is require_catalog_admin_key

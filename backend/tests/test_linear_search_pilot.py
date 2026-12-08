import json
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.main import app
from scripts.create_demo_database import create_demo_database
from scripts.demo_dataset import questions as demo_questions


PILOT_PATH = Path(__file__).resolve().parents[2] / "data/questions/linear_search_pilot.json"
DIFFICULTY_COUNTS = {"easy": 4, "medium": 4, "hard": 4}
CATALOG_HEADERS = {"X-Catalog-Admin-Key": "synthetic-catalog-test-key"}
ANSWER_FIELDS = {"correct_answer", "explanation"}


@pytest.fixture
def pilot_questions():
    return json.loads(PILOT_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def pilot_client(tmp_path, monkeypatch):
    # Seed a fresh demo copy so catalog IDs and prerequisite lookup use real demo data.
    database = create_demo_database(tmp_path / "linear-search-pilot.db")
    engine = create_engine(f"sqlite:///{database.as_posix()}")

    def get_pilot_db():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, get_pilot_db)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        engine.dispose()


def response_json(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def test_linear_search_bank_coverage(pilot_questions):
    assert Counter(row["difficulty"] for row in pilot_questions) == DIFFICULTY_COUNTS
    assert {(row["subject"], row["topic"]) for row in pilot_questions} == {
        ("Data Structures", "Linear Search")
    }
    baseline = demo_questions()
    ids = {row["dataset_id"] for row in pilot_questions}
    assert len(ids) == len(pilot_questions)
    assert all(identifier.strip() for identifier in ids)
    assert ids.isdisjoint(row["dataset_id"] for row in baseline)

    prompts = {row["prompt"].strip().casefold() for row in pilot_questions}
    assert len(prompts) == len(pilot_questions) and "" not in prompts
    assert prompts.isdisjoint(row["prompt"].strip().casefold() for row in baseline)
    for row in pilot_questions:
        options = {option.strip().casefold() for option in row["options"]}
        assert len(row["options"]) == len(options) == 4
        assert "" not in options
        assert row["options"].count(row["correct_answer"]) == 1
        assert row["explanation"].strip()
        assert 0 < row["estimated_solving_time_seconds"] <= 3600


def test_linear_search_catalog_and_assessment(pilot_client, pilot_questions):
    client = pilot_client
    subject = next(
        row for row in response_json(client.get("/subjects")) if row["name"] == "Data Structures"
    )
    topic_params = {"subject_id": subject["id"]}
    topics = response_json(client.get("/topics", params=topic_params))
    arrays = next(topic for topic in topics if topic["name"] == "Arrays")
    assert all(topic["name"] != "Linear Search" for topic in topics)

    topic = response_json(
        client.post(
            "/topics",
            headers=CATALOG_HEADERS,
            json={**topic_params, "name": "Linear Search", "prerequisite_topic_id": arrays["id"]},
        ),
        201,
    )
    topic_id = topic["id"]
    assert topic["prerequisite_topic_id"] == arrays["id"]

    question_fields = (
        "prompt", "difficulty", "options", "correct_answer", "explanation",
        "estimated_solving_time_seconds",
    )
    for row in pilot_questions:
        payload = {field: row[field] for field in question_fields}
        created = response_json(
            client.post(
                "/questions",
                headers=CATALOG_HEADERS,
                json={**payload, "topic_id": topic_id, "question_type": "mcq", "is_sample": True},
            ),
            201,
        )
        assert ANSWER_FIELDS.isdisjoint(created)

    filtered_questions = {}
    for difficulty, expected_count in DIFFICULTY_COUNTS.items():
        matches = response_json(
            client.get("/questions", params={**topic_params, "topic_id": topic_id, "difficulty": difficulty})
        )
        assert len(matches) == expected_count
        assert {question["prompt"] for question in matches} == {
            row["prompt"] for row in pilot_questions if row["difficulty"] == difficulty
        }
        assert all(question["topic_id"] == topic_id and question["difficulty"] == difficulty for question in matches)
        assert all(ANSWER_FIELDS.isdisjoint(question) for question in matches)
        filtered_questions[difficulty] = matches

    medium_questions = filtered_questions["medium"]
    question_ids = [question["id"] for question in medium_questions]
    definition = response_json(
        client.post(
            "/assessments",
            json={**topic_params, "title": "Linear Search pilot", "question_ids": question_ids},
        ),
        201,
    )
    assert definition["question_count"] == 4

    identity = {"email": "linear-search-pilot@example.com", "password": "Synthetic pilot password"}
    response_json(client.post("/auth/register", json={**identity, "full_name": "Pilot Student"}), 201)
    login = response_json(client.post("/auth/login", json=identity))
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    attempt = response_json(client.post(f"/assessments/{definition['id']}/start", headers=headers))
    assert {question["id"] for question in attempt["questions"]} == set(question_ids)
    assert all(ANSWER_FIELDS.isdisjoint(question) for question in attempt["questions"])
    attempt_path = f"/assessments/attempts/{attempt['attempt_id']}"
    assert client.get(f"{attempt_path}/result", headers=headers).status_code == 409

    bank = {row["prompt"]: row for row in pilot_questions}
    first, second, third, fourth = medium_questions
    first_key = bank[first["prompt"]]["correct_answer"]
    second_key = bank[second["prompt"]]["correct_answer"]
    third_key = bank[third["prompt"]]["correct_answer"]
    wrong_option = next(option for option in third["options"] if option != third_key)
    answers = [
        {"question_id": first["id"], "selected_answer": first_key},
        {"question_id": second["id"], "selected_answer": second_key},
        {"question_id": third["id"], "selected_answer": wrong_option},
    ]
    result = response_json(
        client.post(f"/assessments/{attempt['attempt_id']}/submit", headers=headers, json={"answers": answers})
    )
    assert (result["score"], result["total_questions"], result["answered_questions"]) == (50, 4, 3)
    assert result["topic_performance"] == [{
        "topic_id": topic_id,
        "topic_name": "Linear Search",
        "total_questions": 4,
        "answered_questions": 3,
        "correct_answers": 2,
        "score": 50,
    }]
    review = {answer["question_id"]: answer for answer in result["answers"]}
    assert set(review) == set(question_ids)
    assert review[first["id"]]["is_correct"] and review[second["id"]]["is_correct"]
    assert not review[third["id"]]["is_correct"]
    assert review[fourth["id"]]["selected_answer"] is None
    assert not review[fourth["id"]]["is_correct"]
    for question in medium_questions:
        saved = review[question["id"]]
        expected = bank[question["prompt"]]
        assert saved["correct_answer"] == expected["correct_answer"]
        assert saved["explanation"] == expected["explanation"]

    mastery = response_json(client.get("/adaptive/mastery", headers=headers))
    assert (mastery["assessed_topics"], mastery["assessed_questions"], mastery["correct_answers"]) == (1, 4, 2)
    evidence = next(record for record in mastery["topics"] if record["topic_id"] == topic_id)
    assert evidence["assessment_count"] == 1

    fresh_login = response_json(client.post("/auth/login", json=identity))
    recovery_headers = {"Authorization": f"Bearer {fresh_login['access_token']}"}
    assert response_json(client.get(f"{attempt_path}/result", headers=recovery_headers)) == result

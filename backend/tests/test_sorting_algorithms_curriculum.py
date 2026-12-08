import json
from collections import Counter
from pathlib import Path

import pytest

from backend.tests.test_linear_search_pilot import (
    ANSWER_FIELDS,
    CATALOG_HEADERS,
    pilot_client,
    response_json,
)
from scripts.demo_dataset import questions as demo_questions


ROOT = Path(__file__).resolve().parents[2]
QUESTION_DIR = ROOT / "data" / "questions"
DIFFICULTIES = {"easy": 4, "medium": 4, "hard": 4}
QUESTION_FIELDS = (
    "prompt", "difficulty", "options", "correct_answer", "explanation",
    "estimated_solving_time_seconds",
)


@pytest.fixture
def sorting_bank():
    return json.loads((QUESTION_DIR / "sorting_algorithms.json").read_text(encoding="utf-8"))


def test_sorting_algorithms_question_bank(sorting_bank):
    assert {(row["subject"], row["topic"]) for row in sorting_bank} == {
        ("Data Structures", "Sorting Algorithms")
    }
    assert Counter(row["difficulty"] for row in sorting_bank) == DIFFICULTIES
    assert {row["dataset_id"] for row in sorting_bank} == {
        f"sorting-algorithms-{n:02}" for n in range(1, 13)
    }

    pilot = json.loads((QUESTION_DIR / "linear_search_pilot.json").read_text(encoding="utf-8"))
    legacy = json.loads((QUESTION_DIR / "sample_questions.json").read_text(encoding="utf-8"))
    existing_prompts = {row["prompt"].strip().casefold() for row in demo_questions() + pilot}
    existing_prompts.update(row["question"]["prompt"].strip().casefold() for row in legacy)
    drafted_prompts = {row["prompt"].strip().casefold() for row in sorting_bank}
    assert len(drafted_prompts) == 12 and "" not in drafted_prompts
    assert drafted_prompts.isdisjoint(existing_prompts)
    for row in sorting_bank:
        options = {option.strip().casefold() for option in row["options"]}
        assert len(row["options"]) == len(options) == 4 and "" not in options
        assert row["options"].count(row["correct_answer"]) == 1
        assert row["explanation"].strip()


def test_sorting_algorithms_catalog_and_assessment(pilot_client, sorting_bank):
    client = pilot_client
    subjects = response_json(client.get("/subjects"))
    subject_id = next(row["id"] for row in subjects if row["name"] == "Data Structures")
    params = {"subject_id": subject_id}
    topics = response_json(client.get("/topics", params=params))
    arrays = next(row for row in topics if row["name"] == "Arrays")
    created = response_json(client.post(
        "/topics",
        headers=CATALOG_HEADERS,
        json={**params, "name": "Sorting Algorithms", "prerequisite_topic_id": arrays["id"]},
    ), 201)
    topic_id = created["id"]
    refreshed = response_json(client.get("/topics", params=params))
    assert next(row for row in refreshed if row["id"] == topic_id)["prerequisite_topic_id"] == arrays["id"]

    bank_by_id = {}
    for row in sorting_bank:
        question_fields = {key: row[key] for key in QUESTION_FIELDS}
        question = response_json(client.post(
            "/questions",
            headers=CATALOG_HEADERS,
            json={**question_fields, "topic_id": topic_id, "question_type": "mcq", "is_sample": True},
        ), 201)
        assert ANSWER_FIELDS.isdisjoint(question)
        bank_by_id[question["id"]] = row

    for difficulty, count in DIFFICULTIES.items():
        questions = response_json(client.get(
            "/questions", params={**params, "topic_id": topic_id, "difficulty": difficulty}
        ))
        assert len(questions) == count
        assert {question["id"] for question in questions} == {
            question_id for question_id, row in bank_by_id.items() if row["difficulty"] == difficulty
        }
        assert all(ANSWER_FIELDS.isdisjoint(question) for question in questions)

    assessment = response_json(client.post("/assessments", json={
        **params, "title": "Sorting Algorithms curriculum", "question_ids": list(bank_by_id)
    }), 201)
    credentials = {"email": "sorting-algorithms@example.com", "password": "Synthetic sorting password"}
    response_json(client.post(
        "/auth/register", json={**credentials, "full_name": "Sorting Student"}
    ), 201)
    login = response_json(client.post("/auth/login", json=credentials))
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    attempt = response_json(client.post(f"/assessments/{assessment['id']}/start", headers=headers))
    assert {question["id"] for question in attempt["questions"]} == bank_by_id.keys()
    assert all(ANSWER_FIELDS.isdisjoint(question) for question in attempt["questions"])

    answers = [{"question_id": qid, "selected_answer": row["correct_answer"]}
               for qid, row in bank_by_id.items()]
    attempt_id = attempt["attempt_id"]
    result = response_json(client.post(
        f"/assessments/{attempt_id}/submit", headers=headers, json={"answers": answers}
    ))
    assert (result["score"], result["total_questions"], result["answered_questions"]) == (100, 12, 12)
    assert result["topic_performance"] == [{
        "topic_id": topic_id, "topic_name": "Sorting Algorithms", "total_questions": 12,
        "answered_questions": 12, "correct_answers": 12, "score": 100,
    }]
    for answer in result["answers"]:
        row = bank_by_id[answer["question_id"]]
        assert answer["correct_answer"] == row["correct_answer"]
        assert answer["explanation"] == row["explanation"]
    assert response_json(client.get(f"/assessments/attempts/{attempt_id}/result", headers=headers)) == result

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


QUESTION_DIR = Path(__file__).resolve().parents[2] / "data" / "questions"
DIFFICULTIES = {"easy": 4, "medium": 4, "hard": 4}
QUESTION_FIELDS = (
    "prompt", "difficulty", "options", "correct_answer", "explanation",
    "estimated_solving_time_seconds",
)


@pytest.fixture
def binary_search_questions():
    return json.loads((QUESTION_DIR / "binary_search.json").read_text(encoding="utf-8"))


def test_binary_search_question_bank(binary_search_questions):
    bank = binary_search_questions
    assert {(row["subject"], row["topic"]) for row in bank} == {("Data Structures", "Binary Search")}
    assert Counter(row["difficulty"] for row in bank) == DIFFICULTIES
    assert {row["dataset_id"] for row in bank} == {f"binary-search-{index:02}" for index in range(1, 13)}

    pilot = json.loads((QUESTION_DIR / "linear_search_pilot.json").read_text(encoding="utf-8"))
    legacy = json.loads((QUESTION_DIR / "sample_questions.json").read_text(encoding="utf-8"))
    existing_prompts = {row["prompt"].strip().casefold() for row in demo_questions() + pilot}
    existing_prompts.update(row["question"]["prompt"].strip().casefold() for row in legacy)
    prompts = {row["prompt"].strip().casefold() for row in bank}
    assert len(prompts) == 12 and "" not in prompts and prompts.isdisjoint(existing_prompts)
    for row in bank:
        options = {option.strip().casefold() for option in row["options"]}
        assert len(row["options"]) == len(options) == 4 and "" not in options
        assert row["options"].count(row["correct_answer"]) == 1
        assert row["explanation"].strip()


def test_binary_search_prerequisite_filters_and_assessment(pilot_client, binary_search_questions):
    client = pilot_client
    subjects = response_json(client.get("/subjects"))
    subject_id = next(subject["id"] for subject in subjects if subject["name"] == "Data Structures")
    topics = response_json(client.get("/topics", params={"subject_id": subject_id}))
    arrays_id = next(topic["id"] for topic in topics if topic["name"] == "Arrays")
    topic = response_json(client.post(
        "/topics",
        headers=CATALOG_HEADERS,
        json={"subject_id": subject_id, "name": "Binary Search", "prerequisite_topic_id": arrays_id},
    ), 201)
    topic_id = topic["id"]
    saved_topics = response_json(client.get("/topics", params={"subject_id": subject_id}))
    saved_topic = next(row for row in saved_topics if row["id"] == topic_id)
    assert saved_topic["prerequisite_topic_id"] == arrays_id

    keyed_questions = {}
    for row in binary_search_questions:
        payload = {field: row[field] for field in QUESTION_FIELDS}
        question = response_json(client.post(
            "/questions",
            headers=CATALOG_HEADERS,
            json={**payload, "topic_id": topic_id, "question_type": "mcq", "is_sample": True},
        ), 201)
        assert ANSWER_FIELDS.isdisjoint(question)
        keyed_questions[question["id"]] = row

    for level, count in DIFFICULTIES.items():
        filtered = response_json(client.get(
            "/questions", params={"subject_id": subject_id, "topic_id": topic_id, "difficulty": level}
        ))
        assert len(filtered) == count
        assert {row["id"] for row in filtered} == {
            question_id for question_id, row in keyed_questions.items() if row["difficulty"] == level
        }
        assert all(ANSWER_FIELDS.isdisjoint(row) for row in filtered)

    question_ids = list(keyed_questions)
    definition = response_json(client.post(
        "/assessments",
        json={"subject_id": subject_id, "title": "Binary Search curriculum", "question_ids": question_ids},
    ), 201)
    credentials = {"email": "binary-search@example.com", "password": "Synthetic binary search password"}
    response_json(client.post(
        "/auth/register", json={**credentials, "full_name": "Binary Search Student"}
    ), 201)
    login = response_json(client.post("/auth/login", json=credentials))
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    attempt = response_json(client.post(f"/assessments/{definition['id']}/start", headers=headers))
    assert {row["id"] for row in attempt["questions"]} == set(question_ids)
    assert all(ANSWER_FIELDS.isdisjoint(row) for row in attempt["questions"])

    wrong_id, unanswered_id = question_ids[0], question_ids[-1]
    answers = []
    for question_id in question_ids[:-1]:
        row = keyed_questions[question_id]
        choice = row["correct_answer"]
        if question_id == wrong_id:
            choice = next(option for option in row["options"] if option != choice)
        answers.append({"question_id": question_id, "selected_answer": choice})
    attempt_id = attempt["attempt_id"]
    result = response_json(client.post(
        f"/assessments/{attempt_id}/submit", headers=headers, json={"answers": answers}
    ))
    assert (result["total_questions"], result["answered_questions"], result["score"]) == (12, 11, 83.33)
    assert result["topic_performance"] == [{
        "topic_id": topic_id, "topic_name": "Binary Search", "total_questions": 12,
        "answered_questions": 11, "correct_answers": 10, "score": 83.33,
    }]
    review = {row["question_id"]: row for row in result["answers"]}
    assert review.keys() == keyed_questions.keys()
    for question_id, row in keyed_questions.items():
        saved = review[question_id]
        assert saved["correct_answer"] == row["correct_answer"]
        assert saved["explanation"] == row["explanation"]
        assert saved["is_correct"] == (question_id not in {wrong_id, unanswered_id})
    assert review[unanswered_id]["selected_answer"] is None
    assert response_json(client.get(f"/assessments/attempts/{attempt_id}/result", headers=headers)) == result

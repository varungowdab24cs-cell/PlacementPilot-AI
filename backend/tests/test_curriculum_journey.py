from collections import Counter
import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.main import app
from backend.tests.test_adaptive_transitions import get_success, post_success
from scripts.create_curriculum_database import create_curriculum_database
from scripts.curriculum_dataset import TOPICS, benchmark_forms, curriculum_questions
from scripts.validate_demo_database import validate_database


def test_curriculum_has_complete_coverage_and_independent_practice():
    rows = {row["dataset_id"]: row for row in curriculum_questions()}
    forms = benchmark_forms(rows.values())
    target = {key for key, row in rows.items() if row["topic"] in TOPICS}
    assert len(target) == 96
    assert set(forms["benchmark"]).isdisjoint(forms["reassessment"])
    for form in forms.values():
        assert len(set(form)) == 30
        assert set(form) <= target
        assert {rows[key]["topic"] for key in form} == set(TOPICS)
        assert Counter(rows[key]["difficulty"] for key in form) == {"easy": 12, "medium": 12, "hard": 6}
    practice = target - set(forms["benchmark"]) - set(forms["reassessment"])
    assert len(practice) == 36
    assert {(rows[key]["topic"], rows[key]["difficulty"]) for key in practice} == {
        (topic, level) for topic in TOPICS for level in ("easy", "medium", "hard")
    }

    root = Path(__file__).resolve().parents[2]
    lesson_path = root / "frontend_web/src/curriculum_learning_units.json"
    units = json.loads(lesson_path.read_text(encoding="utf-8"))
    assert set(units) == set(TOPICS)
    graded_prompts = {row["prompt"].strip().casefold() for row in rows.values()}
    for unit in units.values():
        assert unit["concept"].strip() and unit["example"].strip() and unit["mistakes"]
        prompts = [unit[exercise]["prompt"].strip().casefold() for exercise in ("practice", "reassessment")]
        assert len(set(prompts)) == 2 and set(prompts).isdisjoint(graded_prompts)
        assert all(unit[exercise]["answer"].strip() for exercise in ("practice", "reassessment"))


def test_curriculum_journey_for_two_learners(tmp_path, monkeypatch):
    database = create_curriculum_database(tmp_path / "curriculum.db")
    assert validate_database(database, curriculum=True)[1] == {
        "subjects": 3, "topics": 11, "questions": 132, "manifest": 132,
    }
    keys = {row["prompt"]: row["correct_answer"] for row in curriculum_questions()}
    engine = create_engine(f"sqlite:///{database.as_posix()}")

    def database_sessions():
        with Session(engine, autoflush=False) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, database_sessions)
    try:
        with TestClient(app) as client:
            verify_learner_journeys(client, keys)
    finally:
        engine.dispose()


def verify_learner_journeys(client, keys):
    learning_topics = {row["name"]: row for row in get_success(client, "/topics", None)}
    forms = {form["phase"]: form for form in get_success(client, "/assessments/curriculum", None)}
    assert {key: row["question_count"] for key, row in forms.items()} == {
        "benchmark": 30, "reassessment": 30,
    }
    journeys = []
    for name, focus, improves in (("algo", "Binary Search", True), ("aptitude", "Profit and Loss", False)):
        credentials = {"email": f"curriculum-{name}@example.com", "password": "Synthetic curriculum password"}
        post_success(client, "/auth/register", {"full_name": f"Curriculum {name}", **credentials})
        headers = sign_in(client, credentials)
        target_id = learning_topics[focus]["id"]
        start = post_success(client, f'/assessments/{forms["benchmark"]["id"]}/start', {}, headers)
        first = submit(client, headers, start, keys, skip_topic=target_id)
        evidence = {row["topic_name"]: row for row in first["topic_performance"]}
        assert set(evidence) == set(TOPICS) and evidence[focus]["score"] == 0
        path = get_success(client, "/adaptive/learning-path", headers)
        items = {item["topic_name"]: item for item in path["items"]}
        target = items[focus]
        prerequisite = "Arrays" if improves else "Percentages"
        assert items[prerequisite]["position"] < target["position"]
        assert target["available_questions"] > 0
        practice = post_success(client, f'/adaptive/learning-path/items/{target["id"]}/start', {}, headers)
        practice_result = submit(client, headers, practice, keys, skip_topic=None if improves else target_id)
        assert practice_result["score"] == (100 if improves else 0)
        saved_path = get_success(client, "/adaptive/learning-path", headers)
        assert next(item for item in saved_path["items"] if item["id"] == target["id"])["practice_state"] == "completed"
        alternate = post_success(client, f'/assessments/{forms["reassessment"]["id"]}/start', {}, headers)
        question_ids = lambda attempt: {row["id"] for row in attempt["questions"]}
        assert question_ids(start).isdisjoint(question_ids(alternate))
        assert question_ids(practice).isdisjoint(question_ids(start) | question_ids(alternate))
        last = submit(client, headers, alternate, keys, skip_topic=None if improves else target_id)
        assert (last["score"] > first["score"]) is improves
        refreshed = sign_in(client, credentials)
        saved = get_success(client, f'/assessments/attempts/{last["attempt_id"]}/result', refreshed)
        assert saved == last
        analytics = get_success(client, "/research/student-analytics", refreshed)
        history = {row["assessment_title"]: row for row in analytics["assessment_history"]}
        assert history["Curriculum benchmark"]["score"] == first["score"]
        assert history["Curriculum reassessment"]["score"] == last["score"]
        mastery = get_success(client, "/adaptive/mastery", refreshed)
        mastery_by_topic = {topic["topic_name"]: topic for topic in mastery["topics"]}
        assert mastery_by_topic[focus]["assessment_count"] == 3
        assert mastery_by_topic[focus]["is_sufficient"]
        journeys.append((refreshed, last["attempt_id"], mastery_by_topic[focus]["accuracy"]))
    assert journeys[0][2] > journeys[1][2]
    assert client.get(f"/assessments/attempts/{journeys[0][1]}/result", headers=journeys[1][0]).status_code == 404


def sign_in(client, credentials):
    return {"Authorization": "Bearer " + post_success(client, "/auth/login", credentials)["access_token"]}


def submit(client, headers, attempt, keys, *, skip_topic):
    answers = []
    for question in attempt["questions"]:
        assert "correct_answer" not in question and "explanation" not in question
        key = keys[question["prompt"]]
        if question["topic_id"] == skip_topic:
            key = next(option for option in question["options"] if option != key)
        answers.append({"question_id": question["id"], "selected_answer": key})
    return post_success(client, f'/assessments/{attempt["attempt_id"]}/submit', {"answers": answers}, headers)

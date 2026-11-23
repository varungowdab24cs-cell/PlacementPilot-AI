import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.models import AssessmentAttempt, StudentAnswer
from backend.tests.test_assessment_recovery import attempt_data, result, submit


@pytest.mark.parametrize("answered", [0, 1, 2])
def test_complete_review_includes_unanswered_and_matches_retry_and_get(attempt_data, answered):
    data = attempt_data
    payload = {"answers": data["payload"]["answers"][:answered]}
    with TestClient(app) as client:
        first = submit(client, data, payload)
        assert first.status_code == 200
        saved = first.json()
        assert saved["answered_questions"] == answered
        assert saved["total_questions"] == len(saved["answers"]) == 2
        assert saved["score"] == (0 if answered == 0 else 50)
        selections = {answer["question_id"]: answer for answer in payload["answers"]}
        for review in saved["answers"]:
            assert review["prompt"].startswith("Synthetic question")
            assert review["options"] == ["A", "B"]
            assert review["correct_answer"] == "A"
            assert review["explanation"] == "Synthetic explanation"
            if review["question_id"] not in selections:
                assert review["selected_answer"] is None
                assert review["time_taken_seconds"] is None
                assert review["is_correct"] is False
            else:
                assert review["selected_answer"] == selections[review["question_id"]]["selected_answer"]
        assert submit(client, data, payload).json() == saved
        assert result(client, data).json() == saved
        assert result(client, data, data["other"]).status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(StudentAnswer)) == answered


def test_question_and_start_content_remain_safe_before_completion(attempt_data):
    data = attempt_data
    with SessionLocal() as db:
        assessment_id = db.get(AssessmentAttempt, data["id"]).assessment_id
    with TestClient(app) as client:
        questions = client.get("/questions").json()
        started = client.post(f"/assessments/{assessment_id}/start", headers=data["headers"])
        assert started.status_code == 200
        for question in questions + started.json()["questions"]:
            assert question["prompt"] and question["options"]
            assert "correct_answer" not in question and "explanation" not in question
            single = client.get(f"/questions/{question['id']}").json()
            assert "correct_answer" not in single and "explanation" not in single
        incomplete = result(client, data)
        assert incomplete.status_code == 409
        assert "correct_answer" not in incomplete.text and "explanation" not in incomplete.text

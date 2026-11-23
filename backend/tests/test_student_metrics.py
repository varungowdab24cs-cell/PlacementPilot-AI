from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.models import Assessment, AssessmentAttempt, Question, StudentAnswer, Topic
from backend.tests.test_assessment_recovery import attempt_data
from backend.tests.test_path_practice import activity, start, payload


def test_accuracy_denominator_mastery_scope_and_legacy_timing(attempt_data):
    data = attempt_data
    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, data['id'])
        assessment_id = attempt.assessment_id
        source = attempt.assessment.questions[0]
        extra = [Question(topic_id=source.topic_id, prompt=f'Additional prompt {i}',
                          options=['A', 'B'], correct_answer='A', question_type='mcq',
                          difficulty='easy', estimated_solving_time_seconds=30) for i in range(2)]
        attempt.assessment.questions.extend(extra)
        other_topic = Topic(subject_id=source.topic.subject_id, name='Unassessed topic')
        db.add(other_topic)
        db.flush()
        db.add(Question(topic_id=other_topic.id, prompt='Unassessed MCQ', options=['A', 'B'],
                        correct_answer='A', question_type='mcq', difficulty='easy',
                        estimated_solving_time_seconds=30))
        db.commit()
        ids = [q.id for q in attempt.assessment.questions]
    with TestClient(app) as client:
        def summary():
            response = client.get('/adaptive/mastery', headers=data['headers'])
            assert response.status_code == 200
            return response.json()
        empty = summary()
        assert empty['observed_accuracy'] is None and empty['overall_score'] is None
        assert empty['assessed_questions'] == empty['assessed_topics'] == empty['classified_topics'] == 0
        assert empty['available_topics'] == 2
        legacy = {'answers': [{'question_id': qid, 'selected_answer': 'A', 'time_taken_seconds': 120}
                              for qid in ids[:3]]}
        first = client.post(f"/assessments/{data['id']}/submit", headers=data['headers'], json=legacy)
        assert first.status_code == 200 and first.json()['score'] == 75
        insufficient = summary()
        assert insufficient['observed_accuracy'] == 75 and insufficient['overall_score'] is None
        assert insufficient['assessed_topics'] == 1 and insufficient['classified_topics'] == 0
        second = client.post(f'/assessments/{assessment_id}/start', headers=data['headers']).json()
        untimed = {'answers': [{'question_id': qid, 'selected_answer': 'A'} for qid in ids[:3]]}
        url = f"/assessments/{second['attempt_id']}/submit"
        sent = client.post(url, headers=data['headers'], json=untimed)
        assert sent.status_code == 200 and sent.json()['score'] == 75
        assert client.post(url, headers=data['headers'], json=untimed).json() == sent.json()
        measured = summary()
        assert (measured['correct_answers'], measured['assessed_questions'], measured['completed_attempts']) == (6, 8, 2)
        assert measured['observed_accuracy'] == 75 and measured['overall_score'] == 81.25
        assert (measured['classified_topics'], measured['assessed_topics'], measured['available_topics']) == (1, 1, 2)
        rows = client.get('/research/student-analytics', headers=data['headers']).json()['assessment_history']
        assert len(rows) == 2 and all(row['average_time_taken_seconds'] is None for row in rows)
        third = client.post(f'/assessments/{assessment_id}/start', headers=data['headers']).json()
        assert client.post(f"/assessments/{third['attempt_id']}/submit", headers=data['headers'], json={'answers': []}).status_code == 200
        assert summary()['observed_accuracy'] == 50 and summary()['assessed_questions'] == 12
        assert client.get('/adaptive/mastery', headers=data['other']).json()['assessed_questions'] == 0
    with SessionLocal() as db:
        assert [a.time_taken_seconds for a in db.scalars(select(StudentAnswer).where(StudentAnswer.attempt_id == data['id']))] == [120] * 3
        assert [a.time_taken_seconds for a in db.scalars(select(StudentAnswer).where(StudentAnswer.attempt_id == second['attempt_id']))] == [0] * 3


def test_path_completion_is_not_accuracy_and_not_double_counted(activity):
    data = activity
    with TestClient(app) as client:
        begun = start(client, data).json()
        url = f"/assessments/{begun['attempt_id']}/submit"
        for _ in range(2):
            assert client.post(url, headers=data['headers'], json=payload(begun)).status_code == 200
        metrics = client.get('/adaptive/mastery', headers=data['headers']).json()
        assert metrics['completed_mcq_activities'] == 1
        assert metrics['completed_attempts'] == 2
        assert metrics['correct_answers'] == 1 and metrics['assessed_questions'] == 4
        assert metrics['observed_accuracy'] == 25

"""Coding outcome/adaptive atomicity, using only isolated synthetic records."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.models import (
    AssessmentAttempt, LearningPath, LearningPathItem, MasteryHistory,
    PracticeRecord, Question, RecommendationHistory, Resource, StudentAnswer,
    Subject, Topic, TopicMastery,
)
from backend.app.routers import external_problems


MODELS = (PracticeRecord, TopicMastery, MasteryHistory, RecommendationHistory,
          LearningPath, LearningPathItem, AssessmentAttempt, StudentAnswer)


def snapshot():
    with SessionLocal() as db:
        return [list(db.execute(select(model.__table__).order_by(model.id))) for model in MODELS]


@pytest.fixture
def coding():
    with SessionLocal() as db:
        subject = Subject(name='Synthetic coding subject')
        db.add(subject); db.flush()
        topic = Topic(subject_id=subject.id, name='Synthetic arrays')
        db.add(topic); db.flush()
        for index in range(4):
            db.add(Question(topic_id=topic.id, prompt=f'Synthetic MCQ {index}', question_type='mcq',
                            difficulty='easy', options=['A', 'B'], correct_answer='A',
                            estimated_solving_time_seconds=30))
        problem = Resource(topic_id=topic.id, title='Synthetic coding problem',
                           resource_type='external_problem', platform='leetcode', difficulty='easy',
                           official_url='https://leetcode.com/problems/two-sum/', is_external=True)
        invalid = Resource(topic_id=topic.id, title='Not a coding problem', resource_type='note')
        db.add_all([problem, invalid]); db.commit()
        ids = problem.id, topic.id, invalid.id
    # Do not include credentials in a fixture's failure representation.
    with TestClient(app, raise_server_exceptions=False) as client:
        owners = []
        for name in ('owner', 'other'):
            account = {'full_name':'Synthetic '+name, 'email':name+'@coding-atomic.example',
                       'password':'synthetic-coding-test-password'}
            assert client.post('/auth/register', json=account).status_code == 201
            token = client.post('/auth/login', json={k:account[k] for k in ('email','password')}).json()['access_token']
            owners.append({'Authorization':'Bearer '+token})
        class Context:
            def __repr__(self): return '<synthetic coding context>'
        context = Context()
        context.client, context.owner, context.other = client, *owners
        context.resource, context.topic, context.invalid = ids
        yield context


def post(context, outcome='solved', **fields):
    return context.client.post(f'/dsa/problems/{context.resource}/attempts', headers=context.owner,
                               json={'outcome':outcome, **fields})


@pytest.mark.parametrize('stage', ['before', 'after'])
def test_recalculation_failure_rolls_back_all_writes(coding, monkeypatch, stage):
    before = snapshot()
    original = external_problems.recalculate_student_mastery
    written = []

    def fail(db, student_id, **kwargs):
        if stage == 'after':
            original(db, student_id, **kwargs)
            written.append((len(list(db.scalars(select(MasteryHistory)))),
                            len(list(db.scalars(select(RecommendationHistory))))))
        raise RuntimeError('Synthetic private failure details')

    monkeypatch.setattr(external_problems, 'recalculate_student_mastery', fail)
    response = post(coding)
    assert response.status_code == 503
    assert 'Synthetic private' not in response.text
    assert written == ([(1, 1)] if stage == 'after' else [])
    assert snapshot() == before
    assert coding.client.get('/dsa/practice/history', headers=coding.owner).json() == []


@pytest.mark.parametrize('outcome,seconds', [('attempted',None), ('solved',0), ('need_help',17), ('skipped',None)])
def test_success_sees_flushed_outcome_and_preserves_contract(coding, monkeypatch, outcome, seconds):
    other_before = coding.client.get('/adaptive/mastery', headers=coding.other).json()
    original = external_problems.recalculate_student_mastery
    observed = []

    def inspect(db, student_id, **kwargs):
        record = db.scalar(select(PracticeRecord).where(PracticeRecord.student_id == student_id))
        observed.append(record.outcome if record else None)
        return original(db, student_id, **kwargs)

    monkeypatch.setattr(external_problems, 'recalculate_student_mastery', inspect)
    response = post(coding, outcome, solving_time_seconds=seconds)
    assert response.status_code == 201
    assert observed == [outcome]
    result = response.json()
    assert result['completion_source'] == 'self_reported' and result['verified'] is False
    assert result['solving_time_seconds'] == seconds and result['outcome'] == outcome
    assert result['topic_id'] == coding.topic and result['resource_id'] == coding.resource
    assert coding.client.get('/dsa/practice/history', headers=coding.owner).json() == [result]
    stats = coding.client.get('/dsa/practice/stats', headers=coding.owner).json()
    assert stats[outcome] == 1 and stats['self_reported_count'] == 1 and stats['verified_count'] == 0
    assert stats['average_solving_time_seconds'] == seconds
    with SessionLocal() as db:
        record = db.scalar(select(PracticeRecord))
        assert record.completed == (outcome == 'solved')
        assert record.questions_completed == int(outcome == 'solved') and record.total_questions == 1
        assert (record.completed_at is not None) == (outcome == 'solved')
        mastery = db.scalar(select(TopicMastery))
        assert mastery.practice_completion == (100 if outcome == 'solved' else 0)
        assert list(db.scalars(select(MasteryHistory)))
        assert list(db.scalars(select(RecommendationHistory)))
    assert coding.client.get('/dsa/practice/history', headers=coding.other).json() == []
    assert coding.client.get('/adaptive/mastery', headers=coding.other).json() == other_before


def test_invalid_requests_leave_no_writes(coding):
    before = snapshot()
    client = coding.client
    assert client.post(f'/dsa/problems/{coding.resource}/attempts', json={'outcome':'solved'}).status_code == 401
    for resource in (999999, coding.invalid):
        assert client.post(f'/dsa/problems/{resource}/attempts', headers=coding.owner,
                           json={'outcome':'solved'}).status_code == 404
    for body in ({'outcome':'invalid'}, {'outcome':'solved','solving_time_seconds':-1}, {}):
        assert client.post(f'/dsa/problems/{coding.resource}/attempts', headers=coding.owner, json=body).status_code == 422
    assert snapshot() == before


def test_response_validation_failure_rolls_back(coding, monkeypatch):
    before = snapshot()
    def invalid_response(**kwargs): raise ValueError('Synthetic response validation failure')
    monkeypatch.setattr(external_problems, 'ExternalProblemAttemptRead', invalid_response)
    response = post(coding)
    assert response.status_code == 503
    assert snapshot() == before


def test_commit_failure_rolls_back(coding):
    before = snapshot()
    reached = []
    def fail_before_commit(db):
        reached.append((len(list(db.scalars(select(PracticeRecord)))),
                        len(list(db.scalars(select(MasteryHistory))))))
        raise RuntimeError('Synthetic commit failure')
    event.listen(SessionLocal.class_, 'before_commit', fail_before_commit)
    try:
        response = post(coding)
    finally:
        event.remove(SessionLocal.class_, 'before_commit', fail_before_commit)
    assert reached == [(1, 1)]
    assert response.status_code == 503
    assert snapshot() == before


def test_f1_retirement_is_atomic_with_coding_outcome(coding, monkeypatch):
    # Genuine evidence: A=75, C=100, P=66.67 => 78.33 (Good).
    # One more solved report raises P to 75 and mastery to 80 (Strong).
    for outcome in ('attempted', 'solved', 'solved'):
        assert post(coding, outcome).status_code == 201
    with SessionLocal() as db:
        ids = list(db.scalars(select(Question.id).order_by(Question.id)))
    definition = coding.client.post('/assessments', json={'title':'Synthetic benchmark','question_ids':ids}).json()['id']
    for _ in range(2):
        started = coding.client.post(f'/assessments/{definition}/start', headers=coding.owner).json()
        body = {'answers':[{'question_id':q['id'],'selected_answer':'A' if i<3 else 'B'}
                           for i,q in enumerate(started['questions'])]}
        assert coding.client.post(f"/assessments/{started['attempt_id']}/submit", headers=coding.owner, json=body).status_code == 200
    path = coding.client.get('/adaptive/learning-path', headers=coding.owner).json()
    assert path['items']
    before = snapshot()
    original = external_problems.recalculate_student_mastery
    retired = []

    def fail_after_retirement(db, student_id, **kwargs):
        original(db, student_id, **kwargs)
        retired.append((db.get(LearningPath, path['id']).status,
                        db.scalar(select(TopicMastery)).mastery_score))
        raise RuntimeError('Synthetic failure after F1 retirement')

    with monkeypatch.context() as patch:
        patch.setattr(external_problems, 'recalculate_student_mastery', fail_after_retirement)
        response = post(coding)
        assert response.status_code == 503
    assert retired == [('superseded', 80)]
    assert snapshot() == before
    assert coding.client.get('/adaptive/learning-path', headers=coding.owner).json()['id'] == path['id']
    assert post(coding).status_code == 201
    with SessionLocal() as db:
        assert db.get(LearningPath, path['id']).status == 'superseded'
        assert db.scalar(select(TopicMastery)).mastery_score == 80
    assert coding.client.get('/adaptive/recommendations', headers=coding.owner).json() == []

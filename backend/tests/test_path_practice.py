from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.tests.test_assessment_recovery import attempt_data, submit
from backend.app.database import SessionLocal, get_db
from backend.app.main import app
from backend.app.models import AssessmentAttempt, LearningPath, LearningPathItem, PracticeRecord, Question, TopicMastery
from backend.app.routers import assessments


@pytest.fixture
def activity(attempt_data):
    data = attempt_data
    with SessionLocal() as db:
        source = db.get(Question, data['payload']['answers'][0]['question_id'])
        for i in range(2):
            db.add(Question(topic_id=source.topic_id, prompt=f'Medium practice {i}?', question_type='mcq',
                options=['A','B'], correct_answer='A', difficulty='medium', estimated_solving_time_seconds=30))
        db.commit()
    with TestClient(app) as client:
        assert submit(client, data).status_code == 200
        path = client.get('/adaptive/learning-path', headers=data['headers']).json()
    data['item'] = path['items'][0]
    return data


def start(client, data, headers=None):
    return client.post(f"/adaptive/learning-path/items/{data['item']['id']}/start", headers=headers or data['headers'])


def payload(started):
    return {'answers':[{'question_id':q['id'],'selected_answer':'B','time_taken_seconds':5} for q in started['questions']]}


def test_real_benchmark_practice_completion_and_evidence(activity):
    data=activity
    assert data['item']['available_questions']==2 and data['item']['difficulty']=='medium'
    with TestClient(app) as client:
        begun=start(client,data); assert begun.status_code==200
        started=begun.json()
        assert start(client,data).json()['attempt_id']==started['attempt_id']
        assert all(q['topic_id']==data['item']['topic_id'] and q['difficulty']=='medium' and 'correct_answer' not in q for q in started['questions'])
        path=client.get('/adaptive/learning-path',headers=data['headers']).json()
        assert path['completed_items']==0
        sent=client.post(f"/assessments/{started['attempt_id']}/submit",headers=data['headers'],json=payload(started))
        assert sent.status_code==200 and sent.json()['score']==0
        assert client.post(f"/assessments/{started['attempt_id']}/submit",headers=data['headers'],json=payload(started)).json()==sent.json()
        assert client.get(f"/assessments/attempts/{started['attempt_id']}/result",headers=data['headers']).json()==sent.json()
        path=client.get('/adaptive/learning-path',headers=data['headers']).json()
        assert path['completed_items']==1 and path['progress']==100
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(PracticeRecord))==1
        mastery=db.scalar(select(TopicMastery))
        assert mastery.assessment_count==2 and mastery.accuracy==25 and mastery.practice_completion is None


def test_foreign_and_forged_completion_rejected(activity):
    data=activity
    with TestClient(app) as client:
        assert start(client,data,data['other']).status_code==404
        response=client.post('/adaptive/practice',headers=data['headers'],json={
            'topic_id':data['item']['topic_id'],'learning_path_item_id':data['item']['id'],
            'activity_type':'practice','difficulty':'medium','completed':True,'total_questions':1,'questions_completed':1})
        assert response.status_code==409


@pytest.mark.parametrize('failure',['adaptive','mismatch','superseded','unanswered'])
def test_failed_practice_cannot_complete(activity,monkeypatch,failure):
    data=activity
    with TestClient(app) as client:
        started=start(client,data).json()
        if failure=='adaptive':
            original=assessments.recalculate_student_mastery
            def fail(*args,**kwargs):
                original(*args,**kwargs)
                raise RuntimeError('synthetic failure')
            monkeypatch.setattr(assessments,'recalculate_student_mastery',fail)
        elif failure in ('mismatch','superseded'):
            with SessionLocal() as db:
                item=db.get(LearningPathItem,data['item']['id'])
                if failure=='mismatch': item.difficulty='hard'
                else: db.get(LearningPath,item.learning_path_id).status='superseded'
                db.commit()
        body=payload(started) if failure!='unanswered' else {'answers':[]}
        response=client.post(f"/assessments/{started['attempt_id']}/submit",headers=data['headers'],json=body)
        assert response.status_code=={'adaptive':503,'mismatch':409,'superseded':409,'unanswered':422}[failure]
    with SessionLocal() as db:
        assert db.get(AssessmentAttempt,started['attempt_id']).completed_at is None
        assert db.get(LearningPathItem,data['item']['id']).status=='pending'
        assert db.scalar(select(func.count()).select_from(PracticeRecord))==0


def test_concurrent_practice_submission_records_once(activity):
    data=activity
    with TestClient(app) as client:
        started=start(client,data).json()
        barrier=Barrier(2)
        def separate_db():
            with SessionLocal() as db:
                db.connection(); barrier.wait(timeout=10); yield db
        app.dependency_overrides[get_db]=separate_db
        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                futures=[workers.submit(client.post,f"/assessments/{started['attempt_id']}/submit",headers=data['headers'],json=payload(started)) for _ in range(2)]
                assert [future.result(timeout=20).status_code for future in futures]==[200,200]
        finally: app.dependency_overrides.pop(get_db)
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(PracticeRecord))==1


def test_unavailable_and_unsupported_activity(activity):
    data=activity
    with SessionLocal() as db:
        item=db.get(LearningPathItem,data['item']['id']); item.difficulty='hard'; db.commit()
    with TestClient(app) as client:
        assert start(client,data).status_code==409
        items=client.get('/adaptive/learning-path',headers=data['headers']).json()['items']
        assert items[0]['available_questions']==0 and items[0]['unavailable_reason']
        with SessionLocal() as db:
            db.get(LearningPathItem,data['item']['id']).activity_type='resource'; db.commit()
        assert start(client,data).status_code==409


def test_additive_link_table_upgrade_preserves_rows():
    from sqlalchemy import inspect
    from backend.app.database import engine, init_db
    from backend.app.models import Student
    from backend.app.models.entities import PathPracticeAttempt
    PathPracticeAttempt.__table__.drop(engine)
    with SessionLocal() as db:
        student=Student(full_name='Upgrade sentinel',email='upgrade@example.com',password_hash='unused')
        db.add(student); db.commit(); identifier=student.id
    init_db()
    assert 'path_practice_attempts' in inspect(engine).get_table_names()
    with SessionLocal() as db:
        assert db.get(Student,identifier).full_name=='Upgrade sentinel'

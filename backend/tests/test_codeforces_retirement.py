"""Legacy catalog rows remain reviewable but cannot initiate new practice."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from backend.app.database import SessionLocal
from backend.app.models import PracticeRecord, Resource, Student, Topic
from backend.app.routers import external_problems
from backend.tests.test_coding_outcome_transaction import coding, snapshot


@pytest.fixture
def legacy(coding):
    with SessionLocal() as db:
        original_topic = db.get(Topic, coding.topic)
        topic = Topic(subject_id=original_topic.subject_id, name='Legacy Codeforces only')
        db.add(topic); db.flush()
        resource = Resource(topic_id=topic.id, title='Synthetic historical Codeforces task',
                            platform='codeforces', difficulty='easy', resource_type='external_problem',
                            official_url='https://codeforces.com/problemset/problem/1/A', is_external=True)
        chef = Resource(topic_id=coding.topic, title='Synthetic CodeChef task', platform='codechef',
                        difficulty='easy', resource_type='external_problem',
                        official_url='https://www.codechef.com/problems/TEST', is_external=True)
        db.add_all([resource, chef]); db.flush()
        student = db.scalar(select(Student).where(Student.email == 'owner@coding-atomic.example'))
        record = PracticeRecord(student_id=student.id, topic_id=topic.id, resource_id=resource.id,
                                activity_type='external_problem', difficulty='easy', completed=True,
                                questions_completed=1, total_questions=1, outcome='solved',
                                solving_time_seconds=0, completion_source='self_reported', verified=False,
                                completed_at=datetime.now(timezone.utc))
        db.add(record); db.commit()
        coding.legacy, coding.chef, coding.saved = resource.id, chef.id, record.id
        coding.legacy_topic = topic.id
    return coding


def test_discovery_excludes_legacy_without_substitution(legacy):
    c = legacy
    before = snapshot()
    for endpoint in ('/dsa/problems', '/dsa/problems/recommendations'):
        for params in ({}, {'difficulty':'easy'}, {'topic_id':c.topic}, {'topic_id':c.legacy_topic}, {'platform':'leetcode'}, {'platform':'codechef'}):
            response = c.client.get(endpoint, headers=c.owner, params=params)
            assert response.status_code == 200
            assert all(p['platform'] in ('leetcode', 'codechef') for p in response.json())
            if 'platform' in params:
                assert all(p['platform'] == params['platform'] for p in response.json())
            if not params:
                assert [p['id'] for p in response.json()] == [c.resource, c.chef]
            if params.get('topic_id') == c.legacy_topic:
                assert response.json() == []
        response = c.client.get(endpoint, headers=c.owner, params={'platform':'codeforces'})
        assert response.status_code == 422
    assert snapshot() == before


def test_legacy_writes_rejected_before_adaptive_work(legacy, monkeypatch):
    c = legacy
    calls = []
    monkeypatch.setattr(external_problems, 'recalculate_student_mastery', lambda *a, **k: calls.append(True))
    before = snapshot()
    for headers in (c.owner, c.other):
        response = c.client.post(f'/dsa/problems/{c.legacy}/attempts', headers=headers,
                                 json={'outcome':'solved','solving_time_seconds':0})
        assert response.status_code == 422
        assert 'Codeforces' in response.json()['detail']
    assert c.client.post(f'/dsa/problems/{c.legacy}/attempts', json={'outcome':'solved'}).status_code == 401
    assert calls == [] and snapshot() == before


def test_history_statistics_and_public_metadata_are_preserved(legacy):
    c = legacy
    before = snapshot()
    history = c.client.get('/dsa/practice/history', headers=c.owner).json()
    assert len(history) == 1 and history[0]['id'] == c.saved
    assert history[0]['resource_id'] == c.legacy and history[0]['solving_time_seconds'] == 0
    assert c.client.get('/dsa/practice/history', headers=c.other).json() == []
    assert c.client.get('/dsa/practice/history').status_code == 401
    assert c.client.get('/dsa/practice/stats', headers=c.owner).json()['solved'] == 1
    assert c.client.get('/dsa/practice/stats', headers=c.other).json()['solved'] == 0
    # Catalog metadata is public today; it contains no student's private history.
    response = c.client.get(f'/dsa/problems/{c.legacy}')
    assert response.status_code == 200 and response.json()['platform'] == 'codeforces'
    assert response.json()['title'] == 'Synthetic historical Codeforces task'
    assert 'student_id' not in response.json() and 'outcome' not in response.json()
    assert snapshot() == before


def test_remaining_platforms_still_accept_outcomes(legacy):
    c = legacy
    for resource in (c.resource, c.chef):
        response = c.client.post(f'/dsa/problems/{resource}/attempts', headers=c.owner,
                                 json={'outcome':'attempted','solving_time_seconds':None})
        assert response.status_code == 201 and response.json()['verified'] is False
    assert len(c.client.get('/dsa/practice/history', headers=c.owner).json()) == 3

"""API transitions established through genuine submissions on isolated storage."""
from statistics import mean, pstdev
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from backend.app.main import app
from backend.app.database import SessionLocal
from backend.app.models import RecommendationHistory, PracticeRecord
from backend.tests.test_adaptive_api import CATALOG_HEADERS as ADMIN

def post_success(client, path, body, headers=None):
    r = client.post(path, json=body, headers=headers)
    assert r.status_code in (200, 201), (path, r.status_code)
    return r.json()

def get_success(client, path, headers):
    r = client.get(path, headers=headers)
    assert r.status_code == 200, (path, r.status_code)
    return r.json()

def register_student(client, name):
    credentials = dict(email=name + '@example.com', password='synthetic-journey-password')
    post_success(client, '/auth/register', dict(full_name='Synthetic ' + name, **credentials))
    return {'Authorization': 'Bearer ' + post_success(client, '/auth/login', credentials)['access_token']}

def create_catalog(client, dependent=False):
    subject = post_success(client, '/subjects', {'name': 'Synthetic journey'}, ADMIN)
    topics = []
    questions = {}
    for name in ['Z prerequisite', 'A dependent'] if dependent else ['Synthetic topic']:
        payload = dict(subject_id=subject['id'], name=name)
        if topics:
            payload['prerequisite_topic_id'] = topics[0]['id']
        t = post_success(client, '/topics', payload, ADMIN)
        topics.append(t)
        for difficulty in ['easy', 'medium']:
            questions[t['id'], difficulty] = []
            for index in range(4):
                question = post_success(client, '/questions', {
                    'topic_id': t['id'],
                    'prompt': f'{name} {difficulty} {index}?',
                    'options': ['A', 'B'],
                    'correct_answer': 'A',
                    'difficulty': difficulty,
                    'estimated_solving_time_seconds': 30,
                }, ADMIN)
                questions[t['id'], difficulty].append(question)
    return (topics, questions)

def submit_answers(client, headers, attempt, correct):
    return post_success(client, f'/assessments/{attempt['attempt_id']}/submit', {'answers': [dict(question_id=q['id'], selected_answer='A' if i < correct else 'B') for i, q in enumerate(attempt['questions'])]}, headers)

def submit_benchmark(client, headers, qs, correct):
    definition = post_success(client, '/assessments', dict(title='Synthetic reassessment', question_ids=[q['id'] for q in qs]))
    a = post_success(client, f'/assessments/{definition['id']}/start', {}, headers)
    return submit_answers(client, headers, a, correct)

def expected_components(scores):
    a = round(mean(scores), 2)
    consistency = round(100 - pstdev(scores), 2) if len(scores) > 1 else None
    return (a, consistency, None if len(scores) < 2 else round((0.6 * a + 0.2 * consistency) / 0.8, 2))

def assert_topic_evidence(client, headers, topic_id, scores):
    summary = get_success(client, '/adaptive/mastery', headers)
    topic = next((row for row in summary['topics'] if row['topic_id'] == topic_id))
    accuracy, consistency, score = expected_components(scores)
    for field, value in [('accuracy', accuracy), ('consistency', consistency), ('mastery_score', score)]:
        if value is None:
            assert topic[field] is None
        else:
            assert topic[field] == pytest.approx(value, abs=0.01, rel=0), (field, topic)
    assert topic['assessment_count'] == len(scores)
    assert topic['is_sufficient'] is (len(scores) >= 2)
    assert topic['practice_completion'] is None
    return topic

def test_practice_then_reassessment():
    with TestClient(app) as client:
        topics, qs = create_catalog(client)
        tid = topics[0]['id']
        headers = register_student(client, 'practice')
        scores = []
        for _ in range(2):
            submit_benchmark(client, headers, qs[tid, 'easy'], 0)
            scores.append(0)
        assert_topic_evidence(client, headers, tid, scores)
        path = get_success(client, '/adaptive/learning-path', headers)
        with SessionLocal() as db:
            history_before = db.scalar(select(func.count()).select_from(RecommendationHistory))
        a = post_success(client, f'/adaptive/learning-path/items/{path['items'][0]['id']}/start', {}, headers)
        saved = submit_answers(client, headers, a, 4)
        scores.append(100)
        assert_topic_evidence(client, headers, tid, scores)
        assert get_success(client, '/assessments/attempts/' + str(a['attempt_id']) + '/result', headers) == saved
        completed = get_success(client, '/adaptive/learning-path', headers)
        assert completed['id'] == path['id'] and completed['completed_items'] == 1
        summary = get_success(client, '/adaptive/mastery', headers)
        assert summary['observed_accuracy'] == pytest.approx(100 / 3, abs=0.01, rel=0)
        assert (summary['completed_attempts'], summary['correct_answers'], summary['assessed_questions']) == (3, 4, 12)
        with SessionLocal() as db:
            assert db.scalar(select(func.count()).select_from(PracticeRecord)) == 1
            history_after = db.scalar(select(func.count()).select_from(RecommendationHistory))
            assert history_after > history_before
        submit_benchmark(client, headers, qs[tid, 'easy'], 4)
        scores.append(100)
        assert_topic_evidence(client, headers, tid, scores)
        new = get_success(client, '/adaptive/learning-path', headers)
        assert new['id'] != path['id']
        assert new['items'][0]['topic_id'] == tid
        assert new['items'][0]['difficulty'] == 'medium'
        assert new['completed_items'] == 0
        summary = get_success(client, '/adaptive/mastery', headers)
        assert summary['observed_accuracy'] == pytest.approx(50, abs=0.01, rel=0)
        assert (summary['completed_attempts'], summary['correct_answers'], summary['assessed_questions']) == (4, 8, 16)
        assert get_success(client, '/assessments/attempts/' + str(a['attempt_id']) + '/result', headers) == saved

def test_prerequisite_ordering_from_real_evidence():
    with TestClient(app) as client:
        topics, qs = create_catalog(client, True)
        pre, dep = [t['id'] for t in topics]
        headers = register_student(client, 'prerequisite')
        scores = []
        for correct in [0, 0] + [4] * 14:
            submit_benchmark(client, headers, qs[pre, 'easy'], correct)
            scores.append(correct * 25)
            t = assert_topic_evidence(client, headers, pre, scores)
            if len(scores) in (1, 2, 16):
                path = get_success(client, '/adaptive/learning-path', headers)
                ids = [i['topic_id'] for i in path['items']]
                wanted = {1: [pre, dep], 2: [pre, dep], 16: [dep]}[len(scores)]
                assert ids == wanted and len(ids) == len(set(ids)), (wanted, ids)
                if len(ids) == 2:
                    assert 'prerequisite' in path['items'][0]['rationale']

def test_supported_difficulty_moves_up_and_down_from_real_scores():
    with TestClient(app) as client:
        topics, qs = create_catalog(client)
        tid = topics[0]['id']
        headers = register_student(client, 'difficulty')
        scores = []
        for correct in [0, 0, 4, 4, 0, 0, 0, 0]:
            submit_benchmark(client, headers, qs[tid, 'easy'], correct)
            scores.append(correct * 25)
            t = assert_topic_evidence(client, headers, tid, scores)
            wanted = ['medium', 'easy', 'easy', 'medium', 'medium', 'easy', 'easy', 'easy'][len(scores) - 1]
            path = get_success(client, '/adaptive/learning-path', headers)
            assert path['items'][0]['difficulty'] == wanted

def test_external_hard_preference_and_catalog_fallback_with_real_scores(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from backend.app.database import get_db
    from scripts.create_demo_database import create_demo_database
    from scripts.demo_dataset import questions as demo_questions
    target = create_demo_database(tmp_path / 'coding.db')
    engine = create_engine('sqlite:///' + target.as_posix(), connect_args={'check_same_thread': False})

    def database():
        with Session(engine) as db:
            yield db
    app.dependency_overrides[get_db] = database
    try:
        with TestClient(app) as client:
            headers = register_student(client, 'external')
            tid = next((t['id'] for t in get_success(client, '/topics', headers) if t['name'] == 'Stacks'))
            qs = [q for q in get_success(client, '/questions', headers) if q['topic_id'] == tid and q['difficulty'] == 'easy']
            keys = {q['prompt']: q['correct_answer'] for q in demo_questions()}
            initial = get_success(client, f'/dsa/problems/recommendations?topic_id={tid}&platform=leetcode', headers)
            assert initial
            assert all((r['preferred_difficulty'] == 'easy' for r in initial))
            for _ in range(2):
                definition = post_success(client, '/assessments', dict(title='Synthetic strong stacks', question_ids=[q['id'] for q in qs]))
                a = post_success(client, f'/assessments/{definition['id']}/start', {}, headers)
                post_success(client, f'/assessments/{a['attempt_id']}/submit', dict(answers=[dict(question_id=q['id'], selected_answer=keys[q['prompt']]) for q in a['questions']]), headers)
            for platform, wanted, fallback in [('leetcode', 'hard', False), ('codechef', 'medium', True)]:
                rows = get_success(client, f'/dsa/problems/recommendations?topic_id={tid}&platform={platform}', headers)
                assert rows
                assert all(((r['preferred_difficulty'], r['difficulty'], r['coverage_fallback']) == ('hard', wanted, fallback) for r in rows))
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()

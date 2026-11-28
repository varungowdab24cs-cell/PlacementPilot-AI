import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.security import create_access_token
from backend.app.database import SessionLocal
from backend.app.main import app
from backend.app.models import PracticeRecord, Resource, Student, Subject, Topic, TopicMastery
from backend.app.services.external_problems import recommend_external_problems
from scripts.coding_problem_dataset import load_problems, problems
from scripts.create_demo_database import create_demo_database
from scripts.load_learning_resources import load_database


@pytest.fixture
def setup():
    with SessionLocal() as db:
        student = Student(full_name='Synthetic coder', email='coder@example.com', password_hash='unused')
        other = Student(full_name='Other coder', email='other@example.com', password_hash='unused')
        subject = Subject(name='Synthetic DSA')
        db.add_all([student, other, subject]); db.flush()
        topic = Topic(subject_id=subject.id, name='Arrays')
        db.add(topic); db.flush()
        for platform in ('leetcode', 'codechef', 'codeforces'):
            for difficulty in ('easy', 'medium', 'hard'):
                db.add(Resource(topic_id=topic.id, title=f'{platform} {difficulty}', resource_type='external_problem',
                    platform=platform, difficulty=difficulty, official_url=f'https://example.com/{platform}/{difficulty}',
                    is_external=True))
        db.add(Resource(topic_id=topic.id, title='Not a coding problem', resource_type='learning_link',
                        url='https://example.com/learn', platform='codechef', difficulty='easy', is_external=True))
        db.commit()
        yield db, student, other, topic


def evidence(db, student, topic, score):
    db.add(TopicMastery(student_id=student.id, topic_id=topic.id, mastery_score=score,
                        is_sufficient=score is not None, assessment_count=2 if score is not None else 1))
    db.commit()


@pytest.mark.parametrize('score,expected,reason', [(None,'easy','Insufficient assessment'), (20,'easy','Weak'),
    (40,'medium','Developing'), (59,'medium','Developing'), (60,'medium','Good'), (80,'hard','Strong')])
def test_policy_exact_classifications(setup, score, expected, reason):
    db, student, _, topic = setup
    evidence(db, student, topic, score)
    result = recommend_external_problems(db, student)
    assert len(result) == 2
    assert {item.resource.difficulty for item in result} == {expected}
    assert all(reason in item.reason and item.preferred_difficulty == expected for item in result)
    assert not any(item.coverage_fallback for item in result)
    assert {item.resource.platform for item in result} == {'leetcode','codechef'}


def test_overrides_strict_filters_fallback_and_user_isolation(setup):
    db, student, other, topic = setup
    evidence(db, student, topic, 90)
    evidence(db, other, topic, 20)
    filtered = recommend_external_problems(db, student, platform='codechef', difficulty='medium', topic_id=topic.id)
    assert len(filtered) == 1 and filtered[0].resource.difficulty == 'medium'
    assert 'explicit medium difficulty filter overrides' in filtered[0].reason
    assert filtered[0].preferred_difficulty == 'hard' and not filtered[0].coverage_fallback
    assert recommend_external_problems(db, student, topic_id=99999) == []
    hard = db.scalar(select(Resource).where(Resource.platform=='codechef', Resource.difficulty=='hard'))
    db.delete(hard); db.commit()
    fallback = recommend_external_problems(db, student, platform='codechef')
    assert len(fallback) == 1 and fallback[0].resource.difficulty == 'medium'
    assert fallback[0].coverage_fallback and 'No hard problems' in fallback[0].reason
    assert recommend_external_problems(db, student, platform='codechef', difficulty='hard') == []
    assert recommend_external_problems(db, other, platform='codechef')[0].resource.difficulty == 'easy'


def test_unsolved_preference_all_solved_review_and_determinism(setup):
    db, student, other, topic = setup
    initial = recommend_external_problems(db, student)
    ids = [item.resource.id for item in initial]
    def solved(who, resource_id):
        db.add(PracticeRecord(student_id=who.id, topic_id=topic.id, resource_id=resource_id,
                activity_type='external_problem', difficulty='easy', completed=True,
                questions_completed=1, total_questions=1, outcome='solved', verified=False))
        db.commit()
    solved(student, ids[0])
    result = recommend_external_problems(db, student)
    assert [item.resource.id for item in result] == ids[1:] + ids[:1]
    assert result[-1].self_reported_solved and 'unverified' in result[-1].reason
    assert [item.resource.id for item in recommend_external_problems(db, other)] == ids
    for resource_id in ids[1:]: solved(student, resource_id)
    result = recommend_external_problems(db, student)
    assert [item.resource.id for item in result] == ids
    assert all(item.self_reported_solved and 'review' in item.reason for item in result)
    assert result == recommend_external_problems(db, student)


def test_weak_evidenced_topics_rank_before_discovery(setup):
    db, student, _, topic = setup
    evidence(db, student, topic, 10)
    discovery = Topic(subject_id=topic.subject_id, name='Stacks')
    db.add(discovery); db.flush()
    db.add(Resource(topic_id=discovery.id,title='Discovery',resource_type='external_problem',
                    platform='codechef',difficulty='easy',official_url='https://example.com/new',is_external=True))
    db.commit()
    result = recommend_external_problems(db, student)
    assert result[0].resource.topic_id == topic.id
    assert result[-1].resource.topic_id == discovery.id


def test_api_codechef_filters_reasons_auth_and_reads_no_side_effects(setup):
    db, student, _, topic = setup
    token = {'Authorization':f'Bearer {create_access_token(student.id)}'}
    with TestClient(app) as client:
        before = {t: db.connection().exec_driver_sql(f'SELECT count(*) FROM {t}').scalar()
                  for t in ('practice_records','learning_paths','topic_mastery','assessment_attempts')}
        for platform in ('codechef','leetcode'):
            response = client.get('/dsa/problems/recommendations', headers=token, params={'platform':platform})
            assert response.status_code == 200
            row = response.json()[0]
            assert row['platform'] == platform and row['difficulty'] == 'easy'
            assert row['subject_name'] == 'Synthetic DSA' and row['topic_id'] == topic.id
            assert 'starting recommendation' in row['recommendation_reason']
            assert client.get(f"/dsa/problems/{row['id']}").status_code == 200
        assert client.get('/dsa/problems/recommendations').status_code == 401
        assert client.get('/dsa/problems?platform=unknown').status_code == 422
        assert client.get('/dsa/problems?difficulty=unknown').status_code == 422
        assert before == {t: db.connection().exec_driver_sql(f'SELECT count(*) FROM {t}').scalar() for t in before}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_curated_coverage_idempotency_and_conflict(tmp_path):
    rows = problems()
    assert len(rows) == 14 and len({r['dataset_id'] for r in rows}) == 14
    assert len({r['official_url'] for r in rows}) == 14
    assert {r['platform'] for r in rows} == {'leetcode','codechef'}
    for topic in ('Arrays', 'Stacks'):
        assert any(r['platform'] == 'leetcode' and r['topic'] == topic
                   and r['difficulty'] == 'hard' and r['platform_difficulty'] == 'Hard'
                   for r in rows)
    path = create_demo_database(tmp_path/'demo.db')
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT count(*) FROM questions').fetchone()[0] == 72
        assert db.execute("SELECT count(*) FROM resources WHERE resource_type='learning_link'").fetchone()[0] == 12
        assert db.execute("SELECT count(*) FROM resources WHERE resource_type='external_problem'").fetchone()[0] == 14
        persisted = db.execute("SELECT s.name,t.name,r.title FROM resources r JOIN topics t ON r.topic_id=t.id JOIN subjects s ON t.subject_id=s.id WHERE r.resource_type='external_problem'").fetchall()
        assert set(persisted) == {(r['subject'],r['topic'],r['title']) for r in rows}
    before = digest(path)
    assert load_database(path, loader=load_problems) == dict(insert=0, unchanged=14, add_columns=[])
    assert load_database(path, apply=True, loader=load_problems)['unchanged'] == 14
    assert digest(path) == before
    with sqlite3.connect(path) as db:
        db.execute("UPDATE resources SET difficulty='hard' WHERE title='Two Sum'")
    conflict = digest(path)
    with pytest.raises(ValueError, match='Conflicting resource'):
        load_database(path, apply=True, loader=load_problems)
    assert digest(path) == conflict


def test_curated_hard_filter_and_incremental_upgrade(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    path = create_demo_database(tmp_path/'hard.db')
    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM resources WHERE difficulty='hard' AND platform='leetcode'")
        original = connection.execute('SELECT * FROM resources ORDER BY id').fetchall()
    assert load_database(path, apply=True, loader=load_problems) == dict(insert=2, unchanged=12, add_columns=[])
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT * FROM resources ORDER BY id LIMIT ?', (len(original),)).fetchall() == original
        assert connection.execute('SELECT count(*) FROM questions').fetchone()[0] == 72
    engine = create_engine(f'sqlite:///{path.as_posix()}')
    try:
        with Session(engine) as db:
            student = Student(full_name='Hard filter check', email='hard@example.com', password_hash='unused')
            db.add(student); db.commit()
            result = recommend_external_problems(db, student, platform='leetcode', difficulty='hard')
            assert {r.resource.title for r in result} == {'Trapping Rain Water', 'Largest Rectangle in Histogram'}
            assert all(r.resource.difficulty == 'hard' and not r.coverage_fallback for r in result)
            for topic in db.scalars(select(Topic).where(Topic.name.in_(['Arrays', 'Stacks']))):
                filtered = recommend_external_problems(db, student, platform='leetcode', difficulty='hard', topic_id=topic.id)
                assert len(filtered) == 1 and filtered[0].resource.topic_id == topic.id
    finally:
        engine.dispose()


def test_disposable_old_schema_loading_preserves_codeforces_and_learning_links(tmp_path):
    path = create_demo_database(tmp_path/'old.db')
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM resources WHERE resource_type='external_problem'")
        db.execute('ALTER TABLE resources DROP COLUMN coding_metadata')
        db.execute("INSERT INTO resources(title,resource_type,platform,difficulty,official_url,is_external,prerequisite_topic_ids,recommended_company_categories) VALUES ('Existing CF','external_problem','codeforces','easy','https://codeforces.com/problemset/problem/1/A',1,'[]','[]')")
        before = db.execute('SELECT * FROM resources ORDER BY id').fetchall()
    hashed = digest(path)
    assert load_database(path,loader=load_problems)['add_columns'] == ['coding_metadata']
    assert digest(path) == hashed
    assert load_database(path,apply=True,loader=load_problems)['insert'] == 14
    with sqlite3.connect(path) as db:
        after = db.execute('SELECT * FROM resources ORDER BY id LIMIT ?', (len(before),)).fetchall()
        assert after == [row+(None,) for row in before]


def test_loader_missing_mapping_refuses_before_inserting(tmp_path):
    path = create_demo_database(tmp_path/'missing.db')
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM resources WHERE resource_type='external_problem'")
        db.execute("UPDATE topics SET name='No longer arrays' WHERE name='Arrays'")
    before = digest(path)
    with pytest.raises(ValueError,match='Missing or ambiguous'):
        load_database(path,apply=True,loader=load_problems)
    assert digest(path) == before


def test_demo_creation_output_uses_dataset_count(tmp_path, monkeypatch, capsys):
    from scripts.create_demo_database import main

    destination = tmp_path / 'cli-demo.db'
    monkeypatch.setattr('sys.argv', ['create_demo_database', '--destination', str(destination)])
    main()
    assert capsys.readouterr().out == (
        f'Created {destination.resolve()}: 72 questions, 6 topics, 12 learning links, '
        f'{len(problems())} coding problems, no student history.\n'
    )
    with sqlite3.connect(destination) as db:
        assert db.execute('SELECT count(*) FROM questions').fetchone()[0] == 72
        assert db.execute("SELECT count(*) FROM resources WHERE resource_type='external_problem'").fetchone()[0] == len(problems())

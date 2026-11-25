"""Bounded coding catalog; no settings/engine imports or live network requests."""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import MetaData, Table, select


def problems():
    from backend.app.schemas.external import ExternalProblemRead

    rows = json.loads((Path(__file__).resolve().parents[1] /
                       'data/resources/curated_coding_problems.json').read_text(encoding='utf-8'))
    identifiers, urls, names = set(), set(), set()
    for row in rows:
        parsed = urlsplit(row['official_url'])
        host = {'leetcode': 'leetcode.com', 'codechef': 'www.codechef.com'}[row['platform']]
        if (parsed.scheme != 'https' or parsed.netloc != host or
                not parsed.path.startswith('/problems/') or parsed.query or parsed.fragment):
            raise ValueError('Invalid official coding destination')
        if (row['dataset_id'] in identifiers or row['official_url'] in urls or
                (row['platform'], row['title']) in names):
            raise ValueError('Duplicate coding identifier, URL, or title')
        identifiers.add(row['dataset_id']); urls.add(row['official_url'])
        names.add((row['platform'], row['title']))
        if not all(row[k].strip() for k in ('subject', 'topic', 'title', 'description', 'dataset_id')):
            raise ValueError('Blank coding metadata')
        ExternalProblemRead(id=1, subject_id=1, subject_name=row['subject'],
                            topic_id=1, topic_name=row['topic'], prerequisite_topic_ids=[],
                            recommended_company_categories=[], **{k: row[k] for k in (
                                'title', 'platform', 'difficulty', 'official_url', 'description',
                                'dataset_id', 'difficulty_source', 'platform_difficulty',
                                'verified_on', 'verification_status')})
    return rows


def load_problems(connection, *, apply=False):
    """Plan before mutation; caller owns the SQLite write reservation/transaction."""
    metadata = MetaData()
    subjects = Table('subjects', metadata, autoload_with=connection)
    topics = Table('topics', metadata, autoload_with=connection)
    table = Table('resources', metadata, autoload_with=connection)
    existing = list(connection.execute(select(table)).mappings())
    pending, unchanged = [], 0
    for row in problems():
        matches = connection.execute(select(topics.c.id).join(
            subjects, topics.c.subject_id == subjects.c.id).where(
            subjects.c.name == row['subject'], topics.c.name == row['topic'])).scalars().all()
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous mapping: {row['subject']} / {row['topic']}")
        values = {k: row[k] for k in ('title', 'platform', 'difficulty', 'official_url', 'description', 'verified_on')}
        values.update(topic_id=matches[0], resource_type='external_problem', is_external=True,
                      url=row['official_url'], provider='LeetCode' if row['platform']=='leetcode' else 'CodeChef',
                      prerequisite_topic_ids=[], recommended_company_categories=[],
                      coding_metadata={k: row[k] for k in ('dataset_id', 'difficulty_source',
                                                          'platform_difficulty', 'verification_status')})
        collisions = [r for r in existing if r['official_url'] == row['official_url']
                      or r['url'] == row['official_url'] or
                      (r['platform'] == row['platform'] and r['title'] == row['title'])]
        if collisions:
            if len(collisions) != 1 or any(collisions[0].get(k) != v for k, v in values.items()):
                raise ValueError(f"Conflicting resource: {row['dataset_id']}; no records overwritten")
            unchanged += 1
        else:
            pending.append(values)
    definitions = {'provider': 'VARCHAR(100)', 'verified_on': 'VARCHAR(10)', 'coding_metadata': 'JSON'}
    missing = [name for name in definitions if name not in table.c]
    report = dict(insert=len(pending), unchanged=unchanged, add_columns=missing)
    if apply:
        for name in missing:
            connection.exec_driver_sql(f'ALTER TABLE resources ADD COLUMN {name} {definitions[name]}')
        if missing:
            table = Table('resources', MetaData(), autoload_with=connection)
        now = datetime.now(timezone.utc)
        for values in pending:
            connection.execute(table.insert().values(**values, created_at=now, updated_at=now))
    return report

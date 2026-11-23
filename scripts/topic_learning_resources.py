"""Curated metadata and transactional, non-overwriting resource loading.

This module deliberately does not import application settings or its engine.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import MetaData, Table, inspect, select


def resources():
    from backend.app.schemas.learning_resource import LearningResourceRead

    rows = json.loads((Path(__file__).resolve().parents[1] /
                       'data/resources/topic_learning_links.json').read_text(encoding='utf-8'))
    identifiers, destinations = set(), set()
    for row in rows:
        if row['dataset_id'] in identifiers or row['url'] in destinations:
            raise ValueError('Duplicate resource identifier or destination')
        identifiers.add(row['dataset_id'])
        destinations.add(row['url'])
        if not row['subject'].strip() or not row['topic'].strip():
            raise ValueError('Missing explicit subject/topic mapping')
        LearningResourceRead(id=1, subject_id=1, topic_id=1,
                             subject_name=row['subject'], topic_name=row['topic'],
                             **{k: row[k] for k in ('title', 'provider', 'url', 'resource_type',
                                                   'description', 'verified_on')})
    return rows


def load_resources(connection, *, apply=False):
    """Caller owns the transaction. Plan everything before any schema/data write."""
    metadata = MetaData()
    subjects = Table('subjects', metadata, autoload_with=connection)
    topics = Table('topics', metadata, autoload_with=connection)
    table = Table('resources', metadata, autoload_with=connection)
    existing = list(connection.execute(select(table)).mappings())
    pending, unchanged = [], 0
    for row in resources():
        matches = connection.execute(select(topics.c.id).join(
            subjects, topics.c.subject_id == subjects.c.id).where(
            subjects.c.name == row['subject'], topics.c.name == row['topic'])).scalars().all()
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous mapping: {row['subject']} / {row['topic']}")
        values = {k: row[k] for k in ('title', 'provider', 'url', 'resource_type', 'description', 'verified_on')}
        values.update(topic_id=matches[0], is_external=True, platform=None, difficulty=None,
                      official_url=None, prerequisite_topic_ids=[], recommended_company_categories=[])
        collisions = [r for r in existing if r['url'] == row['url'] or r['official_url'] == row['url']
                      or (r['topic_id'] == matches[0] and r['title'] == row['title'])]
        if collisions:
            if len(collisions) != 1 or any(collisions[0].get(k) != v for k, v in values.items()):
                raise ValueError(f"Conflicting resource: {row['dataset_id']}; no records overwritten")
            unchanged += 1
        else:
            pending.append(values)
    missing = [name for name in ('provider', 'verified_on') if name not in table.c]
    report = {'insert': len(pending), 'unchanged': unchanged, 'add_columns': missing}
    if apply:
        definitions = {'provider': 'VARCHAR(100)', 'verified_on': 'VARCHAR(10)'}
        for name in missing:
            connection.exec_driver_sql(f'ALTER TABLE resources ADD COLUMN {name} {definitions[name]}')
        if missing:
            table = Table('resources', MetaData(), autoload_with=connection)
        now = datetime.now(timezone.utc)
        for values in pending:
            connection.execute(table.insert().values(**values, created_at=now, updated_at=now))
    return report

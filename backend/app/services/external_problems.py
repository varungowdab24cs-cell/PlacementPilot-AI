from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.models import PracticeRecord, Resource, Student, TopicMastery


EXTERNAL_PROBLEM_TYPE = "external_problem"
SUPPORTED_PLATFORMS = ("leetcode", "codeforces", "codechef")
DISCOVERY_PLATFORMS = ("leetcode", "codechef")


def external_problem_query(
    *,
    platform: str | None = None,
    topic_id: int | None = None,
    difficulty: str | None = None,
    include_retired: bool = False,
):
    query = (
        select(Resource)
        .where(
            Resource.resource_type == EXTERNAL_PROBLEM_TYPE,
            Resource.is_external.is_(True),
            Resource.platform.in_(SUPPORTED_PLATFORMS if include_retired else DISCOVERY_PLATFORMS),
            Resource.official_url.is_not(None),
        )
        .options(selectinload(Resource.topic))
        .order_by(Resource.id)
    )
    if platform is not None:
        query = query.where(Resource.platform == platform)
    if topic_id is not None:
        query = query.where(Resource.topic_id == topic_id)
    if difficulty is not None:
        query = query.where(Resource.difficulty == difficulty)
    return query


@dataclass(frozen=True)
class ProblemRecommendation:
    resource: Resource
    reason: str
    preferred_difficulty: str
    coverage_fallback: bool
    self_reported_solved: bool


def recommend_external_problems(
    db: Session, student: Student, *, platform: str | None = None,
    topic_id: int | None = None, difficulty: str | None = None, limit: int = 10,
) -> list[ProblemRecommendation]:
    from backend.app.services.adaptive import MasteryConfig, classify_mastery

    from backend.app.core.config import get_settings

    config = MasteryConfig.from_settings(get_settings())
    resources = list(db.scalars(external_problem_query(
        platform=platform, topic_id=topic_id, difficulty=difficulty)).all())
    mastery = {r.topic_id: r for r in db.scalars(select(TopicMastery).where(
        TopicMastery.student_id == student.id)).all()}
    solved = set(db.scalars(select(PracticeRecord.resource_id).where(
        PracticeRecord.student_id == student.id, PracticeRecord.activity_type == EXTERNAL_PROBLEM_TYPE,
        PracticeRecord.outcome == 'solved', PracticeRecord.resource_id.is_not(None))).all())
    categories = {v.casefold() for v in (student.target_company_categories or [])}
    levels = {'easy': 0, 'medium': 1, 'hard': 2}
    groups = {}
    for resource in resources:
        groups.setdefault(resource.topic_id, []).append(resource)
    ranked = []
    for topic, candidates in groups.items():
        record = mastery.get(topic)
        sufficient = record is not None and record.is_sufficient and record.mastery_score is not None
        level = classify_mastery(record.mastery_score, config) if sufficient else 'Insufficient data'
        preferred = {'Weak': 'easy', 'Developing': 'medium', 'Good': 'medium',
                     'Strong': 'hard', 'Insufficient data': 'easy'}[level]
        if sufficient:
            reason = f'{level} estimated topic mastery ({record.mastery_score:g}/100); policy recommends {preferred} practice.'
        else:
            reason = 'Insufficient assessment evidence; easy introductory practice is a starting recommendation, not a diagnosis of weakness.'
        chosen = difficulty or preferred
        fallback = False
        if difficulty:
            reason += f' Your explicit {difficulty} difficulty filter overrides automatic selection.'
        elif not any(r.difficulty == chosen for r in candidates):
            available = {r.difficulty for r in candidates}
            chosen = min(available, key=lambda value: (abs(levels[value]-levels[preferred]), levels[value]))
            fallback = True
            reason += f' No {preferred} problems match the current topic/platform filters; using {chosen} as a coverage fallback.'
        for resource in candidates:
            if resource.difficulty != chosen:
                continue
            was_solved = resource.id in solved
            detail = reason
            if was_solved:
                detail += ' Previously self-reported solved (unverified); offered for review after unsolved matches.'
            category_match = bool(categories.intersection(v.casefold() for v in (resource.recommended_company_categories or [])))
            priority = {'Weak': 0, 'Developing': 1, 'Insufficient data': 2, 'Good': 3, 'Strong': 4}[level]
            score = record.mastery_score if sufficient else 0
            key = (was_solved, priority, score, not category_match, resource.id)
            ranked.append((key, ProblemRecommendation(resource, detail, preferred, fallback, was_solved)))
    return [item for _, item in sorted(ranked, key=lambda pair: pair[0])[:limit]]


def practice_statistics(records: Iterable) -> dict[str, int | float | None]:
    records = list(records)
    counts = {outcome: 0 for outcome in ("attempted", "solved", "need_help", "skipped")}
    solving_times: list[int] = []
    self_reported = 0
    verified = 0
    for record in records:
        if record.outcome in counts:
            counts[record.outcome] += 1
        if record.solving_time_seconds is not None:
            solving_times.append(record.solving_time_seconds)
        if record.verified:
            verified += 1
        else:
            self_reported += 1
    return {
        **counts,
        "average_solving_time_seconds": (
            round(sum(solving_times) / len(solving_times), 2)
            if solving_times
            else None
        ),
        "self_reported_count": self_reported,
        "verified_count": verified,
    }

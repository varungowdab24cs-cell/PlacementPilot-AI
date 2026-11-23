"""Descriptive metrics from completed attempts, separate from mastery estimates."""

from sqlalchemy import select, func
from sqlalchemy.orm import Session, selectinload

from backend.app.models import Assessment, AssessmentAttempt, PracticeRecord, Question


def observed_performance(db: Session, student_id: int) -> dict:
    attempts = db.scalars(
        select(AssessmentAttempt).where(
            AssessmentAttempt.student_id == student_id,
            AssessmentAttempt.completed_at.is_not(None),
        ).options(
            selectinload(AssessmentAttempt.assessment).selectinload(Assessment.questions),
            selectinload(AssessmentAttempt.answers),
        )
    ).all()
    total = correct = 0
    assessed_topics = set()
    for attempt in attempts:
        questions = {question.id: question for question in attempt.assessment.questions}
        total += len(questions)  # Includes unanswered questions; each attempt counted once.
        correct += sum(answer.question_id in questions and answer.is_correct is True
                       for answer in attempt.answers)
        assessed_topics.update(question.topic_id for question in questions.values())
    available_topics = len(set(db.scalars(
        select(Question.topic_id).where(Question.question_type == "mcq")
    ).all()))
    completed_mcq_activities = db.scalar(select(func.count()).select_from(PracticeRecord).where(
        PracticeRecord.student_id == student_id,
        PracticeRecord.activity_type == "mcq_assessment",
        PracticeRecord.completed.is_(True),
    ))
    return dict(
        observed_accuracy=round(correct / total * 100, 2) if total else None,
        correct_answers=correct, assessed_questions=total,
        completed_attempts=len(attempts), assessed_topics=len(assessed_topics),
        available_topics=available_topics, completed_mcq_activities=completed_mcq_activities,
    )

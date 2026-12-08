from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.app.models import Assessment, AssessmentAttempt, LearningPath, LearningPathItem, Question, PracticeRecord
from backend.app.models.entities import CurriculumBenchmarkForm, PathPracticeAttempt, assessment_questions
from backend.app.schemas.assessment import AssessmentQuestion, AssessmentStartResponse


def _practice_questions(item):
    reserved = select(assessment_questions.c.question_id).join(
        CurriculumBenchmarkForm, CurriculumBenchmarkForm.assessment_id == assessment_questions.c.assessment_id
    )
    return select(Question).where(
        Question.topic_id == item.topic_id, Question.difficulty == item.difficulty,
        Question.question_type == "mcq", Question.id.not_in(reserved),
    )


def availability(db, item):
    if item.activity_type != 'practice':
        return 0, 'This activity type is not available as MCQ practice.'
    count = len(list(db.scalars(_practice_questions(item).with_only_columns(Question.id))))
    return count, None if count else 'No MCQs match this topic and difficulty. Complete another benchmark or contact the catalog maintainer.'


def owned_item(db, item_id, student_id):
    item = db.scalar(select(LearningPathItem).join(LearningPath).where(
        LearningPathItem.id == item_id, LearningPath.student_id == student_id))
    if item is None:
        raise HTTPException(404, 'Learning path item not found')
    if db.get(LearningPath, item.learning_path_id).status != 'active':
        raise HTTPException(409, 'This path has been superseded. Open the current learning path; this practice cannot complete the old item.')
    return item


def practice_discovery(db, item, student_id):
    link = db.get(PathPracticeAttempt, item.id)
    if link is None:
        return dict(practice_state='not_started', attempt_id=None, result_attempt_id=None)
    attempt = db.get(AssessmentAttempt, link.attempt_id)
    if attempt is None or attempt.student_id != student_id:
        raise HTTPException(409, 'Linked practice is unavailable; contact support.')
    completed = attempt.completed_at is not None
    return dict(practice_state='completed' if completed else 'in_progress',
                attempt_id=attempt.id, result_attempt_id=attempt.id if completed else None)


def validate_resume(db, attempt):
    link = db.scalar(select(PathPracticeAttempt).where(PathPracticeAttempt.attempt_id == attempt.id))
    if link is not None:
        item = owned_item(db, link.learning_path_item_id, attempt.student_id)
        if item.status == 'completed' or item.activity_type != 'practice' or any(
            q.topic_id != item.topic_id or q.difficulty != item.difficulty or q.question_type != 'mcq'
            for q in attempt.assessment.questions
        ):
            raise HTTPException(409, 'Practice content no longer matches the path item')
    if not attempt.assessment.questions:
        raise HTTPException(409, 'Saved assessment questions are unavailable; contact support.')
    return link


def start_practice(db: Session, item_id: int, student_id: int):
    db.rollback()
    with db.begin():
        db.execute(text('UPDATE learning_path_items SET id=id WHERE id=:id'), {'id':item_id})
        item = owned_item(db, item_id, student_id)
        count, reason = availability(db, item)
        if reason:
            raise HTTPException(409, reason)
        if item.status == 'completed':
            raise HTTPException(409, 'This activity is already completed.')
        link = db.get(PathPracticeAttempt, item.id)
        if link:
            attempt = db.get(AssessmentAttempt, link.attempt_id)
            if attempt is None or attempt.student_id != student_id:
                raise HTTPException(409, 'Linked practice is unavailable; contact support.')
            if attempt.completed_at is not None:
                raise HTTPException(409, 'This practice is completed. Review the saved result.')
            validate_resume(db, attempt)
        else:
            questions = list(db.scalars(_practice_questions(item).order_by(Question.id).limit(4)))
            assessment = Assessment(title=f'MCQ practice: {item.topic.name}', questions=questions)
            db.add(assessment); db.flush()
            attempt = AssessmentAttempt(assessment_id=assessment.id, student_id=student_id,
                                        started_at=datetime.now(timezone.utc))
            db.add(attempt); db.flush()
            db.add(PathPracticeAttempt(learning_path_item_id=item.id, attempt_id=attempt.id))
        return AssessmentStartResponse(attempt_id=attempt.id, assessment_id=attempt.assessment_id,
            started_at=attempt.started_at, questions=[AssessmentQuestion.model_validate(q, from_attributes=True)
                                                      for q in sorted(attempt.assessment.questions, key=lambda q: q.id)])


def complete_practice(db, attempt):
    link = db.scalar(select(PathPracticeAttempt).where(PathPracticeAttempt.attempt_id == attempt.id))
    if link is None:
        return False
    item = owned_item(db, link.learning_path_item_id, attempt.student_id)
    if item.status == 'completed':
        raise HTTPException(409, 'Activity is already completed')
    if item.activity_type != 'practice' or any(
        q.topic_id != item.topic_id or q.difficulty != item.difficulty or q.question_type != 'mcq'
        for q in attempt.assessment.questions
    ):
        raise HTTPException(409, 'Practice content no longer matches the path item')
    if len(attempt.answers) != len(attempt.assessment.questions):
        raise HTTPException(422, 'Answer every practice question before completing this activity')
    questions = {q.id: q for q in attempt.assessment.questions}
    if any(answer.answer_text not in questions[answer.question_id].options for answer in attempt.answers):
        raise HTTPException(422, 'Select a listed option for every practice question')
    item.status = 'completed'; item.completed_at = attempt.completed_at
    db.add(PracticeRecord(student_id=attempt.student_id, topic_id=item.topic_id,
        learning_path_item_id=item.id, activity_type='mcq_assessment', difficulty=item.difficulty,
        completed=True, questions_completed=len(attempt.answers), total_questions=len(attempt.answers),
        completed_at=attempt.completed_at, completion_source='assessment', verified=True))
    return True

from datetime import datetime, timezone
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from backend.app.core.dependencies import get_current_student
from backend.app.database import get_db
from backend.app.models import (
    Assessment,
    AssessmentAttempt,
    Experiment,
    ExperimentAssignment,
    Question,
    Student,
    StudentAnswer,
    Subject,
)
from backend.app.models.entities import CurriculumBenchmarkForm
from backend.app.schemas.assessment import (
    AssessmentAttemptRead,
    AnswerResult,
    AssessmentCreate,
    AssessmentQuestion,
    AssessmentRead,
    AssessmentResult,
    AssessmentStartResponse,
    AssessmentHistoryRead,
    AssessmentSubmission,
    CurriculumBenchmarkRead,
    TopicPerformance,
)
from backend.app.services.assessment import (
    answer_is_correct,
    build_topic_performance,
    normalise_answer,
)
from backend.app.services.mastery import recalculate_student_mastery
from backend.app.services.path_practice import complete_practice, validate_resume

router = APIRouter(prefix="/assessments", tags=["assessments"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentStudent = Annotated[Student, Depends(get_current_student)]


def _assessment_response(assessment: Assessment) -> AssessmentRead:
    return AssessmentRead(
        id=assessment.id,
        subject_id=assessment.subject_id,
        title=assessment.title,
        description=assessment.description,
        question_count=len(assessment.questions),
        created_at=assessment.created_at,
        updated_at=assessment.updated_at,
    )


@router.post("", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreate,
    db: DatabaseSession,
) -> AssessmentRead:
    if payload.subject_id is not None and db.get(Subject, payload.subject_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    questions = list(
        db.scalars(select(Question).where(Question.id.in_(payload.question_ids))).all()
    )
    questions_by_id = {question.id: question for question in questions}
    if len(questions_by_id) != len(payload.question_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more questions were not found",
        )
    if payload.subject_id is not None and any(
        question.topic.subject_id != payload.subject_id for question in questions
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="All questions must belong to the assessment subject",
        )

    assessment = Assessment(
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        description=payload.description,
        questions=[questions_by_id[question_id] for question_id in payload.question_ids],
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return _assessment_response(assessment)


@router.get("", response_model=list[AssessmentRead])
def list_assessments(db: DatabaseSession) -> list[AssessmentRead]:
    assessments = list(
        db.scalars(
            select(Assessment)
            .options(selectinload(Assessment.questions))
            .order_by(Assessment.id)
        ).all()
    )
    return [_assessment_response(assessment) for assessment in assessments]


@router.get("/curriculum", response_model=list[CurriculumBenchmarkRead])
def list_curriculum_benchmarks(db: DatabaseSession) -> list[CurriculumBenchmarkRead]:
    forms = db.scalars(
        select(CurriculumBenchmarkForm).options(
            selectinload(CurriculumBenchmarkForm.assessment).selectinload(Assessment.questions)
        ).order_by(CurriculumBenchmarkForm.phase)
    )
    return [
        CurriculumBenchmarkRead(id=form.assessment_id, title=form.assessment.title, phase=form.phase,
                                question_count=len(form.assessment.questions))
        for form in forms
    ]


@router.get("/history", response_model=list[AssessmentHistoryRead])
def assessment_history(
    student: CurrentStudent,
    db: DatabaseSession,
) -> list[AssessmentHistoryRead]:
    attempts = list(
        db.scalars(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.student_id == student.id,
                AssessmentAttempt.completed_at.is_not(None),
            )
            .options(
                selectinload(AssessmentAttempt.assessment),
                selectinload(AssessmentAttempt.answers),
            )
            .order_by(AssessmentAttempt.completed_at.desc())
        ).all()
    )
    return [
        AssessmentHistoryRead(
            attempt_id=attempt.id,
            assessment_id=attempt.assessment_id,
            assessment_title=attempt.assessment.title,
            score=attempt.score,
            answered_questions=len(attempt.answers),
            completed_at=attempt.completed_at,
        )
        for attempt in attempts
    ]


@router.post("/{assessment_id}/start", response_model=AssessmentStartResponse)
def start_assessment(
    assessment_id: int,
    student: CurrentStudent,
    db: DatabaseSession,
    experiment_id: Optional[int] = Query(default=None),
    phase: Optional[Literal["pre", "post"]] = Query(default=None),
) -> AssessmentStartResponse:
    assessment = db.scalar(
        select(Assessment)
        .where(Assessment.id == assessment_id)
        .options(selectinload(Assessment.questions))
    )
    if assessment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    if not assessment.questions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Assessment has no questions",
        )

    if phase is not None and experiment_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An experiment is required when specifying an assessment phase",
        )
    if experiment_id is not None:
        assignment = db.scalar(
            select(ExperimentAssignment).where(
                ExperimentAssignment.experiment_id == experiment_id,
                ExperimentAssignment.student_id == student.id,
            )
        )
        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student is not assigned to this experiment",
            )
        if db.get(Experiment, experiment_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")

    started_at = datetime.now(timezone.utc)
    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        student_id=student.id,
        started_at=started_at,
        experiment_id=experiment_id,
        assessment_phase=phase,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    questions = [
        AssessmentQuestion(
            id=question.id,
            topic_id=question.topic_id,
            prompt=question.prompt,
            question_type=question.question_type,
            difficulty=question.difficulty,
            options=question.options,
            estimated_solving_time_seconds=question.estimated_solving_time_seconds,
        )
        for question in assessment.questions
    ]
    return AssessmentStartResponse(
        attempt_id=attempt.id,
        assessment_id=assessment.id,
        started_at=attempt.started_at,
        questions=questions,
    )


def _owned_attempt(db: Session, attempt_id: int, student_id: int) -> AssessmentAttempt:
    attempt = db.scalar(
        select(AssessmentAttempt)
        .where(AssessmentAttempt.id == attempt_id, AssessmentAttempt.student_id == student_id)
        .options(
            selectinload(AssessmentAttempt.assessment)
            .selectinload(Assessment.questions).selectinload(Question.topic),
            selectinload(AssessmentAttempt.answers).selectinload(StudentAnswer.question),
        )
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Assessment attempt not found")
    return attempt


def _completed_result(attempt: AssessmentAttempt) -> AssessmentResult:
    if attempt.completed_at is None:
        raise HTTPException(status_code=409, detail="Assessment attempt is not completed")
    if attempt.score is None:
        raise HTTPException(status_code=409, detail="Saved result is incomplete; contact support")
    answers = sorted(attempt.answers, key=lambda answer: answer.question_id)
    answers_by_id = {answer.question_id: answer for answer in answers}
    return AssessmentResult(
        attempt_id=attempt.id,
        assessment_id=attempt.assessment_id,
        score=attempt.score,
        total_questions=len(attempt.assessment.questions),
        answered_questions=len(answers),
        completed_at=attempt.completed_at.replace(tzinfo=timezone.utc),
        answers=[
            AnswerResult(
                question_id=question.id,
                prompt=question.prompt,
                options=question.options,
                selected_answer=answers_by_id[question.id].answer_text if question.id in answers_by_id else None,
                correct_answer=question.correct_answer,
                explanation=question.explanation,
                is_correct=answers_by_id[question.id].is_correct if question.id in answers_by_id else False,
                time_taken_seconds=answers_by_id[question.id].time_taken_seconds if question.id in answers_by_id else None,
            )
            for question in sorted(attempt.assessment.questions, key=lambda question: question.id)
        ],
        topic_performance=build_topic_performance(
            attempt.assessment.questions,
            {answer.question_id: (answer.is_correct, answer.time_taken_seconds) for answer in answers},
        ),
    )


@router.get("/attempts/{attempt_id}", response_model=AssessmentAttemptRead)
def get_safe_attempt(attempt_id: int, student: CurrentStudent, db: DatabaseSession):
    attempt = _owned_attempt(db, attempt_id, student.id)
    from backend.app.models.entities import PathPracticeAttempt
    link = db.scalar(select(PathPracticeAttempt).where(PathPracticeAttempt.attempt_id == attempt.id))
    if attempt.completed_at is None:
        validate_resume(db, attempt)
    return AssessmentAttemptRead(
        attempt_id=attempt.id, assessment_id=attempt.assessment_id,
        started_at=attempt.started_at.replace(tzinfo=timezone.utc),
        completed_at=attempt.completed_at.replace(tzinfo=timezone.utc) if attempt.completed_at else None,
        status='completed' if attempt.completed_at else 'in_progress',
        learning_path_item_id=link.learning_path_item_id if link else None,
        result_attempt_id=attempt.id if attempt.completed_at else None,
        questions=[AssessmentQuestion.model_validate(q, from_attributes=True)
                   for q in sorted(attempt.assessment.questions, key=lambda q: q.id)],
    )


@router.get("/attempts/{attempt_id}/result", response_model=AssessmentResult)
def get_assessment_result(
    attempt_id: int, student: CurrentStudent, db: DatabaseSession,
) -> AssessmentResult:
    return _completed_result(_owned_attempt(db, attempt_id, student.id))


@router.post("/{attempt_id}/submit", response_model=AssessmentResult)
def submit_assessment(
    attempt_id: int,
    payload: AssessmentSubmission,
    student: CurrentStudent,
    db: DatabaseSession,
) -> AssessmentResult:
    student_id = student.id
    # Authentication performed a read in this request's session. End that read
    # transaction before acquiring the write reservation, avoiding stale SQLite
    # read snapshots. This route owns the entire following transaction.
    db.rollback()
    try:
        with db.begin():
            # First database operation is a write, before reading completion.
            # SQLite serializes writers across connections/processes. A waiting
            # duplicate reads the committed result after the winner finishes.
            # Raw SQL avoids updating timestamps on an identical retry.
            db.execute(text(
                "UPDATE assessment_attempts SET id = id "
                "WHERE id = :attempt_id AND student_id = :student_id"
            ), {"attempt_id": attempt_id, "student_id": student_id})
            attempt = _owned_attempt(db, attempt_id, student_id)
            if attempt.completed_at is not None:
                incoming = {
                    answer.question_id: (normalise_answer(answer.selected_answer), answer.time_taken_seconds)
                    for answer in payload.answers
                }
                persisted = {
                    answer.question_id: (normalise_answer(answer.answer_text), answer.time_taken_seconds)
                    for answer in attempt.answers
                }
                if incoming != persisted:
                    raise HTTPException(status_code=409, detail="Completed attempt has a different submission")
                return _completed_result(attempt)

            questions = {question.id: question for question in attempt.assessment.questions}
            if not questions:
                raise HTTPException(status_code=409, detail="Assessment has no questions; contact support")
            if any(answer.question_id not in questions for answer in payload.answers):
                raise HTTPException(status_code=422, detail="Submission contains a question outside this assessment")
            now = datetime.now(timezone.utc)
            correct_count = 0
            for answer in payload.answers:
                question = questions[answer.question_id]
                correct = answer_is_correct(answer.selected_answer, question.correct_answer)
                correct_count += int(correct)
                attempt.answers.append(StudentAnswer(
                    student_id=student_id, question_id=question.id,
                    answer_text=answer.selected_answer, is_correct=correct,
                    time_taken_seconds=answer.time_taken_seconds, answered_at=now,
                ))
            attempt.score = round(correct_count / len(questions) * 100, 2)
            attempt.completed_at = now
            # Session autoflush is disabled. Adaptive queries must see the new
            # answers/completion before collecting evidence.
            db.flush()
            is_practice = complete_practice(db, attempt)
            db.flush()
            if is_practice:
                recalculate_student_mastery(db, student_id, commit=False, create_learning_path=False)
            else:
                recalculate_student_mastery(db, student_id, commit=False)
            result = _completed_result(attempt)
        return result
    except HTTPException:
        raise
    except Exception:
        # Includes lock timeouts and adaptive failures; the context rolls back.
        # Do not return/log SQL parameters, student data, or internal exceptions.
        raise HTTPException(
            status_code=503,
            detail="Submission could not be confirmed. Check the saved result, then retry if the attempt is incomplete.",
        ) from None

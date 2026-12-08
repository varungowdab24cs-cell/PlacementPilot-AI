from datetime import datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin, int_pk


assessment_questions = Table(
    "assessment_questions",
    Base.metadata,
    Column(
        "assessment_id",
        ForeignKey("assessments.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "question_id",
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Student(TimestampMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "semester IS NULL OR semester > 0",
            name="ck_student_semester_positive",
        ),
    )

    id: Mapped[int_pk]
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String(120))
    semester: Mapped[Optional[int]]
    programming_language_preference: Mapped[Optional[str]] = mapped_column(String(80))
    target_company_categories: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    preparation_goals: Mapped[Optional[str]] = mapped_column(Text)

    assessment_attempts: Mapped[list["AssessmentAttempt"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    answers: Mapped[list["StudentAnswer"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    topic_mastery: Mapped[list["TopicMastery"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    practice_records: Mapped[list["PracticeRecord"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    mastery_history: Mapped[list["MasteryHistory"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    recommendation_history: Mapped[list["RecommendationHistory"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    learning_paths: Mapped[list["LearningPath"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    experiment_assignments: Mapped[list["ExperimentAssignment"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class Subject(TimestampMixin, Base):
    __tablename__ = "subjects"

    id: Mapped[int_pk]
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    topics: Mapped[list["Topic"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="subject")


class Topic(TimestampMixin, Base):
    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("subject_id", "name", name="uq_topic_subject_name"),
    )

    id: Mapped[int_pk]
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prerequisite_topic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    subject: Mapped["Subject"] = relationship(back_populates="topics")
    prerequisite: Mapped[Optional["Topic"]] = relationship(
        "Topic",
        remote_side="Topic.id",
        foreign_keys=[prerequisite_topic_id],
        back_populates="dependent_topics",
    )
    dependent_topics: Mapped[list["Topic"]] = relationship(
        "Topic",
        foreign_keys=[prerequisite_topic_id],
        back_populates="prerequisite",
    )
    questions: Mapped[list["Question"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )
    mastery_records: Mapped[list["TopicMastery"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )
    resources: Mapped[list["Resource"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )
    practice_records: Mapped[list["PracticeRecord"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )
    mastery_history: Mapped[list["MasteryHistory"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )
    recommendation_history: Mapped[list["RecommendationHistory"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan"
    )


class Question(TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(
            "estimated_solving_time_seconds > 0",
            name="ck_question_estimated_time_positive",
        ),
    )

    id: Mapped[int_pk]
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    correct_answer: Mapped[str] = mapped_column(String(500), nullable=False)
    explanation: Mapped[Optional[str]] = mapped_column(Text)
    estimated_solving_time_seconds: Mapped[int] = mapped_column(nullable=False, default=60)
    is_sample: Mapped[bool] = mapped_column(nullable=False, default=False)

    topic: Mapped["Topic"] = relationship(back_populates="questions")
    assessments: Mapped[list["Assessment"]] = relationship(
        secondary=assessment_questions, back_populates="questions"
    )
    answers: Mapped[list["StudentAnswer"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"

    id: Mapped[int_pk]
    subject_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    subject: Mapped[Optional["Subject"]] = relationship(back_populates="assessments")
    questions: Mapped[list["Question"]] = relationship(
        secondary=assessment_questions, back_populates="assessments"
    )
    attempts: Mapped[list["AssessmentAttempt"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class CurriculumBenchmarkForm(Base):
    __tablename__ = "curriculum_benchmark_forms"

    phase: Mapped[str] = mapped_column(String(20), primary_key=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    assessment: Mapped[Assessment] = relationship()


class Experiment(TimestampMixin, Base):
    __tablename__ = "experiments"

    id: Mapped[int_pk]
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    starts_at: Mapped[datetime] = mapped_column(nullable=False)
    ends_at: Mapped[Optional[datetime]]

    assignments: Mapped[list["ExperimentAssignment"]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan"
    )
    assessment_attempts: Mapped[list["AssessmentAttempt"]] = relationship(
        back_populates="experiment"
    )


class ExperimentAssignment(TimestampMixin, Base):
    __tablename__ = "experiment_assignments"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "student_id",
            name="uq_experiment_assignment_student",
        ),
    )

    id: Mapped[int_pk]
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(nullable=False)

    experiment: Mapped["Experiment"] = relationship(back_populates="assignments")
    student: Mapped["Student"] = relationship(back_populates="experiment_assignments")


class AssessmentAttempt(TimestampMixin, Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[int_pk]
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[Optional[float]]
    started_at: Mapped[datetime] = mapped_column(nullable=False)
    completed_at: Mapped[Optional[datetime]]
    experiment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"), index=True
    )
    assessment_phase: Mapped[Optional[str]] = mapped_column(String(20))

    assessment: Mapped["Assessment"] = relationship(back_populates="attempts")
    student: Mapped["Student"] = relationship(back_populates="assessment_attempts")
    experiment: Mapped[Optional["Experiment"]] = relationship(
        back_populates="assessment_attempts"
    )
    answers: Mapped[list["StudentAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class StudentAnswer(TimestampMixin, Base):
    __tablename__ = "student_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_answer_attempt_question"),
        CheckConstraint(
            "time_taken_seconds >= 0",
            name="ck_answer_time_taken_non_negative",
        ),
    )

    id: Mapped[int_pk]
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[Optional[bool]]
    time_taken_seconds: Mapped[int] = mapped_column(nullable=False, default=0)
    answered_at: Mapped[datetime] = mapped_column(nullable=False)

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="answers")
    student: Mapped["Student"] = relationship(back_populates="answers")
    question: Mapped["Question"] = relationship(back_populates="answers")


class TopicMastery(TimestampMixin, Base):
    __tablename__ = "topic_mastery"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_mastery_student_topic"),
        CheckConstraint(
            "mastery_score >= 0 AND mastery_score <= 100",
            name="ck_mastery_score_range",
        ),
    )

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mastery_score: Mapped[Optional[float]] = mapped_column()
    accuracy: Mapped[Optional[float]]
    consistency: Mapped[Optional[float]]
    practice_completion: Mapped[Optional[float]]
    assessment_count: Mapped[int] = mapped_column(nullable=False, default=0)
    mastery_level: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Insufficient data"
    )
    is_sufficient: Mapped[bool] = mapped_column(nullable=False, default=False)

    student: Mapped["Student"] = relationship(back_populates="topic_mastery")
    topic: Mapped["Topic"] = relationship(back_populates="mastery_records")


class LearningPath(TimestampMixin, Base):
    __tablename__ = "learning_paths"

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")

    student: Mapped["Student"] = relationship(back_populates="learning_paths")
    items: Mapped[list["LearningPathItem"]] = relationship(
        back_populates="learning_path", cascade="all, delete-orphan"
    )


class PathPracticeAttempt(Base):
    """One server-selected assessment attempt per MCQ path activity."""
    __tablename__ = "path_practice_attempts"
    learning_path_item_id: Mapped[int] = mapped_column(
        ForeignKey("learning_path_items.id"), primary_key=True
    )
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id"), unique=True, nullable=False
    )


class PracticeRecord(TimestampMixin, Base):
    __tablename__ = "practice_records"
    __table_args__ = (
        CheckConstraint(
            "completed IN (0, 1)",
            name="ck_practice_completed_boolean",
        ),
        CheckConstraint(
            "solving_time_seconds IS NULL OR solving_time_seconds >= 0",
            name="ck_practice_solving_time_nonnegative",
        ),
    )

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    completed: Mapped[bool] = mapped_column(nullable=False, default=False)
    questions_completed: Mapped[int] = mapped_column(nullable=False, default=0)
    total_questions: Mapped[int] = mapped_column(nullable=False, default=0)
    completed_at: Mapped[Optional[datetime]]
    resource_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("resources.id", ondelete="SET NULL"), index=True
    )
    outcome: Mapped[str] = mapped_column(String(20), nullable=False, default="attempted")
    solving_time_seconds: Mapped[Optional[int]]
    completion_source: Mapped[str] = mapped_column(
        String(30), nullable=False, default="self_reported"
    )
    verified: Mapped[bool] = mapped_column(nullable=False, default=False)
    learning_path_item_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("learning_path_items.id", ondelete="SET NULL"), index=True
    )

    student: Mapped["Student"] = relationship(back_populates="practice_records")
    topic: Mapped["Topic"] = relationship(back_populates="practice_records")
    learning_path_item: Mapped[Optional["LearningPathItem"]] = relationship(
        back_populates="practice_records"
    )
    resource: Mapped[Optional["Resource"]] = relationship(
        back_populates="practice_records"
    )


class LearningPathItem(TimestampMixin, Base):
    __tablename__ = "learning_path_items"

    id: Mapped[int_pk]
    learning_path_id: Mapped[int] = mapped_column(
        ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    completed_at: Mapped[Optional[datetime]]

    learning_path: Mapped["LearningPath"] = relationship(back_populates="items")
    topic: Mapped["Topic"] = relationship()
    practice_records: Mapped[list["PracticeRecord"]] = relationship(
        back_populates="learning_path_item"
    )


class MasteryHistory(TimestampMixin, Base):
    __tablename__ = "mastery_history"

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mastery_score: Mapped[Optional[float]]
    accuracy: Mapped[Optional[float]]
    consistency: Mapped[Optional[float]]
    practice_completion: Mapped[Optional[float]]
    assessment_count: Mapped[int] = mapped_column(nullable=False, default=0)
    mastery_level: Mapped[str] = mapped_column(String(30), nullable=False)
    is_sufficient: Mapped[bool] = mapped_column(nullable=False, default=False)
    formula_version: Mapped[str] = mapped_column(String(30), nullable=False)

    student: Mapped["Student"] = relationship(back_populates="mastery_history")
    topic: Mapped["Topic"] = relationship(back_populates="mastery_history")


class RecommendationHistory(TimestampMixin, Base):
    __tablename__ = "recommendation_history"

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="recommended")

    student: Mapped["Student"] = relationship(back_populates="recommendation_history")
    topic: Mapped["Topic"] = relationship(back_populates="recommendation_history")


class Resource(TimestampMixin, Base):
    __tablename__ = "resources"

    id: Mapped[int_pk]
    topic_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(30), nullable=False)
    url: Mapped[Optional[str]] = mapped_column(String(500))
    coding_metadata: Mapped[Optional[dict]] = mapped_column(JSON)
    provider: Mapped[Optional[str]] = mapped_column(String(100))
    verified_on: Mapped[Optional[str]] = mapped_column(String(10))
    platform: Mapped[Optional[str]] = mapped_column(String(30), index=True)
    difficulty: Mapped[Optional[str]] = mapped_column(String(20), index=True)
    official_url: Mapped[Optional[str]] = mapped_column(String(500))
    prerequisite_topic_ids: Mapped[list[int]] = mapped_column(
        JSON, nullable=False, default=list
    )
    recommended_company_categories: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_external: Mapped[bool] = mapped_column(nullable=False, default=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)

    topic: Mapped[Optional["Topic"]] = relationship(back_populates="resources")
    practice_records: Mapped[list["PracticeRecord"]] = relationship(
        back_populates="resource"
    )


class ChatSession(TimestampMixin, Base):
    __tablename__ = "chat_sessions"

    id: Mapped[int_pk]
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[Optional[str]] = mapped_column(String(150))

    student: Mapped["Student"] = relationship(back_populates="chat_sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ChatMessage(TimestampMixin, Base):
    __tablename__ = "chat_messages"

    id: Mapped[int_pk]
    session_id: Mapped[int] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    session: Mapped["ChatSession"] = relationship(back_populates="messages")

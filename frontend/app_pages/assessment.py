from datetime import datetime, timezone
from math import isfinite

from pydantic import ValidationError
from backend.app.schemas.assessment import AssessmentQuestion, AssessmentResult, AssessmentStartResponse

import streamlit as st

from frontend.components.formatting import percentage
from frontend.components.layout import page_header
from frontend.services.api_client import ApiError, SessionExpired, get_api_client


def _question_count(
    available_count: int,
    slider=None,
) -> int:
    if available_count <= 0:
        return 0
    if available_count == 1:
        return 1
    if slider is None:
        slider = st.slider
    return slider(
        "Questions in this benchmark",
        min_value=1,
        max_value=available_count,
        value=min(available_count, 5),
    )


def _content_valid(prompt, options) -> bool:
    return (
        isinstance(prompt, str) and bool(prompt.strip())
        and isinstance(options, list) and len(options) >= 2
        and all(isinstance(option, str) and bool(option.strip()) for option in options)
    )


def _parse_questions(value) -> list[dict]:
    if not isinstance(value, list):
        raise ValueError("Missing questions")
    questions = [AssessmentQuestion.model_validate(item).model_dump() for item in value]
    if len({item["id"] for item in questions}) != len(questions) or any(
        not _content_valid(item["prompt"], item["options"])
        or item["estimated_solving_time_seconds"] <= 0 for item in questions
    ):
        raise ValueError("Invalid question content")
    return questions


def _validated_result(value, *, expected_attempt_id=None) -> dict | None:
    try:
        result = AssessmentResult.model_validate(value).model_dump()
        total, answered = result["total_questions"], result["answered_questions"]
        reviews = result["answers"]
        expected = expected_attempt_id if expected_attempt_id is not None else st.session_state.get("assessment_attempt_id")
        if (
            (expected is not None and result["attempt_id"] != expected)
            or
            not isfinite(result["score"]) or not 0 <= result["score"] <= 100
            or total <= 0 or not 0 <= answered <= total or len(reviews) != total
            or len({item["question_id"] for item in reviews}) != total
            or sum(item["selected_answer"] is not None for item in reviews) != answered
            or any(not _content_valid(item["prompt"], item["options"])
                   or item["correct_answer"] not in item["options"] for item in reviews)
        ):
            raise ValueError("Invalid result content")
        return result
    except (ValidationError, ValueError, TypeError):
        st.error("The assessment result is missing or invalid. Check the saved result again or contact support.")
        return None


def _literal_content(value: str) -> None:
    # Catalog strings are plain text, not trusted Markdown or HTML. Preformatted
    # blocks preserve code, whitespace, and symbols such as the C '*' operator.
    st.code(value, language=None, wrap_lines=True)


def _clear_answer_widgets() -> None:
    for key in list(st.session_state):
        if key.startswith(("assessment_option_", "assessment_question_", "assessment_answer_")):
            st.session_state.pop(key, None)


def _clear_assessment() -> None:
    _clear_answer_widgets()
    for key in (
        "assessment_attempt_id", "assessment_questions", "assessment_started_at",
        "assessment_answers", "assessment_result", "assessment_submission_payload",
        "assessment_answer_attempt_id",
        "path_practice_rejected", "path_practice_active",
        "assessment_resume_notice",
    ):
        st.session_state.pop(key, None)


def _ensure_assessment_owner():
    token = st.session_state.get('access_token')
    owner = st.session_state.get('assessment_owner')
    if owner is not None and owner != token:
        _clear_assessment()
        st.session_state.pop('path_practice_feedback', None)
    st.session_state.assessment_owner = token


def _can_open_attempt(attempt_id, replace=False):
    current = st.session_state.get('assessment_attempt_id')
    if current != attempt_id and 'assessment_submission_payload' in st.session_state:
        st.error('Resolve the pending submission before opening another attempt. Its original payload is kept.')
        return False
    if current != attempt_id and 'assessment_questions' in st.session_state and not replace:
        st.error('Keep your current draft, or explicitly choose to discard its unsaved answers before switching.')
        return False
    return True


def _resume_path_attempt(started, *, replace=False, navigate=None, resumed=True):
    _ensure_assessment_owner()
    try:
        safe = AssessmentStartResponse.model_validate(started).model_dump()
        questions = _parse_questions(safe['questions'])
        if not questions:
            raise ValueError('Missing questions')
    except (ValidationError, ValueError, TypeError):
        st.error('The saved practice questions are missing or invalid. Your current draft is kept.')
        return
    attempt_id = safe['attempt_id']
    if not _can_open_attempt(attempt_id, replace):
        return
    same = st.session_state.get('assessment_attempt_id') == attempt_id
    if not same or not ('assessment_questions' in st.session_state or 'assessment_submission_payload' in st.session_state):
        _clear_assessment()
        st.session_state.assessment_attempt_id = attempt_id
        st.session_state.assessment_answer_attempt_id = attempt_id
        st.session_state.assessment_questions = questions
        st.session_state.assessment_started_at = safe['started_at'].isoformat()
        st.session_state.assessment_answers = {}
        if resumed:
            st.session_state.assessment_resume_notice = (
                'Resumed the same saved attempt. Unsaved selections from a previous browser session were not retained. '
                'Questions use the current catalog, not a historical snapshot.')
    st.session_state.path_practice_active = True
    if navigate is not None:
        st.switch_page(navigate)
    st.rerun()


def _review_path_result(api, attempt_id, *, replace=False, navigate=None):
    _ensure_assessment_owner()
    if not _can_open_attempt(attempt_id, replace):
        return
    result = _validated_result(api.get(f'/assessments/attempts/{attempt_id}/result'),
                               expected_attempt_id=attempt_id)
    if result is None:
        return
    _clear_assessment()
    st.session_state.assessment_attempt_id = attempt_id
    st.session_state.assessment_result = result
    if navigate is not None:
        st.switch_page(navigate)
    st.rerun()


def _start_assessment(api, assessment_id: int, *, started=None, navigate=None) -> None:
    _ensure_assessment_owner()
    if "assessment_submission_payload" in st.session_state:
        st.error("Resolve the pending submission before starting another assessment.")
        return
    if started is None:
        started = api.post(f"/assessments/{assessment_id}/start")
    try:
        started = AssessmentStartResponse.model_validate(started).model_dump()
        questions = _parse_questions(started["questions"])
        if not questions:
            raise ValueError("Empty assessment")
    except (ValidationError, ValueError, TypeError):
        st.session_state.pop('path_practice_active', None)
        st.error("The backend did not return valid assessment questions. Refresh the selection or contact support.")
        return
    _clear_assessment()
    st.session_state.assessment_attempt_id = started["attempt_id"]
    st.session_state.assessment_answer_attempt_id = started["attempt_id"]
    st.session_state.assessment_questions = questions
    st.session_state.assessment_started_at = datetime.now(timezone.utc).isoformat()
    st.session_state.assessment_answers = {}
    if navigate is not None:
        st.session_state.path_practice_active = True
        st.switch_page(navigate)
    st.rerun()


def _render_result(result: dict) -> None:
    result = _validated_result(result)
    if result is None:
        return
    st.subheader("Assessment result")
    st.metric("Score", f"{result['score']:.0f}%")
    st.caption(
        f"{result['answered_questions']} answered · "
        f"{result['total_questions'] - result['answered_questions']} unanswered · "
        f"{result['total_questions']} questions in total."
    )
    st.caption("Review text and options use the current question catalog, not a historical snapshot.")
    for number, answer in enumerate(result["answers"], start=1):
        status = ("Not answered" if answer["selected_answer"] is None
                  else "Correct" if answer["is_correct"] else "Review")
        with st.expander(f"Question {number} of {result['total_questions']} · {status}", expanded=True):
            _literal_content(answer["prompt"])
            for position, option in enumerate(answer["options"], start=1):
                st.caption(f"Option {position}")
                _literal_content(option)
            st.text("Your answer")
            _literal_content(answer["selected_answer"] if answer["selected_answer"] is not None else "Not answered")
            st.text("Correct answer")
            _literal_content(answer["correct_answer"])
            if answer["explanation"]:
                st.text("Explanation")
                _literal_content(answer["explanation"])
    if result.get("topic_performance"):
        st.subheader("Topic performance")
        st.dataframe(
            [{"Topic": item["topic_name"], "Score": percentage(item["score"]),
              "Answered": f"{item['answered_questions']}/{item['total_questions']}"}
             for item in result["topic_performance"]],
            width="stretch", hide_index=True,
        )
    if "learning_path_page" in st.session_state:
        st.page_link(st.session_state.learning_path_page, label="Open My Learning Path")
    else:
        st.info("Open My Learning Path from the sidebar.")
    st.caption("View the existing learning-path page for available next activities.")


def render() -> None:
    _ensure_assessment_owner()
    api = get_api_client()
    page_header("Benchmark assessment", "Choose a focused question set and measure your current readiness.")
    if "assessment_result" in st.session_state:
        _render_result(st.session_state.assessment_result)
        if st.button("Start another assessment"):
            _clear_assessment()
            st.rerun()
        return

    if "assessment_questions" in st.session_state:
        _render_active_assessment(api)
        return

    subjects = api.get("/subjects")
    if not subjects:
        st.info("No subjects are available yet.")
        return
    subject = st.selectbox("Subject", subjects, format_func=lambda item: item["name"])
    topics = api.get("/topics", params={"subject_id": subject["id"]})
    topic_options = [{"id": None, "name": "All topics"}] + topics
    topic = st.selectbox("Topic", topic_options, format_func=lambda item: item["name"])
    difficulty = st.selectbox("Difficulty", ["All", "easy", "medium", "hard"])
    params = {"subject_id": subject["id"]}
    if topic["id"] is not None:
        params["topic_id"] = topic["id"]
    if difficulty != "All":
        params["difficulty"] = difficulty
    try:
        questions = _parse_questions(api.get("/questions", params=params))
    except (ValidationError, ValueError, TypeError):
        st.error("The question list is missing or invalid. Refresh the selection or contact support.")
        return
    st.caption(f"{len(questions)} stored questions match this selection.")
    if not questions:
        st.warning("No questions match these filters. Try All topics, another difficulty, or another subject.")
        return
    count = _question_count(len(questions))
    assessments = api.get("/assessments")
    st.subheader("Start benchmark")
    if st.button("Create and start benchmark", type="primary"):
        assessment = api.post(
            "/assessments",
            json={
                "subject_id": subject["id"],
                "title": f"{subject['name']} benchmark",
                "description": "Frontend-created benchmark assessment.",
                "question_ids": [question["id"] for question in questions[:count]],
            },
        )
        _start_assessment(api, assessment["id"])
    if assessments:
        st.subheader("Previously created assessments")
        selected = st.selectbox(
            "Assessment",
            assessments,
            format_func=lambda item: f"{item['title']} · {item['question_count']} questions",
        )
        if st.button("Start selected assessment"):
            _start_assessment(api, selected["id"])


def _render_active_assessment(api) -> None:
    if st.session_state.get('assessment_resume_notice'):
        st.info(st.session_state.assessment_resume_notice)
    if "assessment_submission_payload" in st.session_state:
        _render_submission_recovery(api)
        return
    try:
        questions = _parse_questions(st.session_state.assessment_questions)
        if not questions:
            st.warning("This assessment has no questions. Return to selection and choose another assessment.")
            if st.button("Back to question selection"):
                _clear_assessment()
                st.rerun()
            return
        attempt_id = st.session_state.assessment_attempt_id
        started_at = datetime.fromisoformat(st.session_state.assessment_started_at)
        if started_at.tzinfo is None:
            raise ValueError("Missing start timezone")
    except (ValidationError, ValueError, TypeError, AttributeError):
        st.error("Assessment content or session state is missing or invalid. Refresh the assessment or contact support.")
        if st.button("Back to question selection"):
            _clear_assessment()
            st.rerun()
        return
    if st.session_state.get("assessment_answer_attempt_id") != attempt_id:
        _clear_answer_widgets()
        st.session_state.assessment_answers = {}
        st.session_state.assessment_answer_attempt_id = attempt_id
    answers = st.session_state.assessment_answers
    total_seconds = sum(question["estimated_solving_time_seconds"] for question in questions)
    elapsed = max(0, int((datetime.now(timezone.utc) - started_at).total_seconds()))
    remaining = max(0, total_seconds - elapsed)
    st.subheader("Assessment in progress")
    st.progress(min(elapsed / total_seconds, 1.0), text=f"Estimated time remaining: {remaining // 60}m {remaining % 60:02d}s")
    st.caption("The timer updates on interaction. Per-question solving time is not measured.")
    index = st.selectbox(
        "Question", range(len(questions)),
        format_func=lambda item: f"Question {item + 1} of {len(questions)}",
        key=f"assessment_question_{attempt_id}",
        persist_state="session",
    )
    question = questions[index]
    st.subheader(f"Question {index + 1} of {len(questions)}")
    _literal_content(question["prompt"])
    st.caption(f"Difficulty: {question['difficulty']}")
    for position, option in enumerate(question["options"], start=1):
        st.caption(f"Option {position}")
        _literal_content(option)
    # None is the internal sentinel. Real options, even 'Not answered', are
    # represented by their integer position rather than a colliding label.
    current = answers.get(question["id"])
    current_index = question["options"].index(current) if current in question["options"] else None
    choices = [None, *range(len(question["options"]))]
    choice = st.radio(
        "Choose an answer", choices,
        format_func=lambda item: "Not answered" if item is None else f"Option {item + 1}",
        index=choices.index(current_index),
        key=f"assessment_option_{attempt_id}_{question['id']}",
        persist_state="session",
    )
    if choice is None:
        answers.pop(question["id"], None)
    else:
        answers[question["id"]] = question["options"][choice]
    st.caption(f"{len(answers)} answered · {len(questions) - len(answers)} unanswered")
    st.info("Unanswered questions count as incorrect. Your score uses all questions in this assessment.")
    if st.button("Submit assessment", type="primary"):
        st.session_state.assessment_submission_payload = {
            "answers": [
                {
                    "question_id": question_id,
                    "selected_answer": answer,
                }
                for question_id, answer in st.session_state.assessment_answers.items()
            ]
        }
        _send_pending_submission(api)
        _render_submission_recovery(api)


def _save_result(result: dict) -> None:
    result = _validated_result(result)
    if result is None:
        return
    st.session_state.assessment_result = result
    if st.session_state.pop('path_practice_active', False):
        st.session_state.path_practice_feedback = "Practice completed. Completion records finishing all questions, not correctness or demonstrated mastery."
    st.session_state.pop("assessment_questions", None)
    st.session_state.pop("assessment_submission_payload", None)
    st.rerun()


def _send_pending_submission(api) -> None:
    try:
        result = api.submit_assessment(
            st.session_state.assessment_attempt_id,
            st.session_state.assessment_submission_payload,
        )
    except SessionExpired:
        raise
    except ApiError as exc:
        if st.session_state.get('path_practice_active') and exc.status_code in (409, 422):
            st.session_state.path_practice_rejected = True
        st.error(exc.detail)
        st.info("Your submission is retained. Check the saved result before retrying.")
        return
    _save_result(result)


def _render_submission_recovery(api) -> None:
    st.info("Submission pending confirmation. Your original answers and timing are retained.")
    if st.button("Check saved result"):
        try:
            result = api.get(f"/assessments/attempts/{st.session_state.assessment_attempt_id}/result")
        except SessionExpired:
            raise
        except ApiError as exc:
            st.warning("This attempt is still incomplete. You can retry the same submission."
                       if exc.status_code == 409 else exc.detail)
        else:
            _save_result(result)
    if st.button("Retry same submission"):
        _send_pending_submission(api)
    if st.session_state.get('path_practice_rejected'):
        if st.button('Leave incomplete practice and return to learning path'):
            destination = st.session_state.get('learning_path_page')
            _clear_assessment()
            if destination is not None:
                st.switch_page(destination)
            st.rerun()

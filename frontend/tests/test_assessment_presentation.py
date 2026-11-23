from copy import deepcopy

import pytest
from streamlit.testing.v1 import AppTest


QUESTIONS = [
    {"id": 11, "topic_id": 1, "prompt": "Read every line:\n```c\nif (x < 2) {\n    return *ptr;\n}\n```\n<b>literal HTML</b>",
     "question_type": "mcq", "difficulty": "easy", "options": ["Not answered", "x < 2\nreturn *ptr;"],
     "estimated_solving_time_seconds": 30},
    {"id": 22, "topic_id": 1, "prompt": "Second full prompt?", "question_type": "mcq",
     "difficulty": "easy", "options": ["A", "B"], "estimated_solving_time_seconds": 30},
]

PAGE = '''
from copy import deepcopy
from datetime import datetime, timezone
import streamlit as st
from frontend.app_pages.assessment import _render_active_assessment, _render_result, _start_assessment
from frontend.services.api_client import ApiError

if "initialized" not in st.session_state:
    st.session_state.initialized = True
    st.session_state.assessment_attempt_id = 7
    st.session_state.assessment_questions = st.session_state.fixture_questions
    st.session_state.assessment_started_at = datetime.now(timezone.utc).isoformat()
    st.session_state.assessment_answers = {}
    st.session_state.calls = []

class SyntheticApi:
    def post(self, path):
        st.session_state.calls.append(("START", path))
        return {"attempt_id": 8, "assessment_id": 1, "started_at": datetime.now(timezone.utc).isoformat(),
                "questions": st.session_state.fixture_questions}

    def submit_assessment(self, attempt_id, payload):
        st.session_state.calls.append(("SUBMIT", attempt_id, deepcopy(payload)))
        if st.session_state.get("ambiguous", False):
            raise ApiError(0, "Synthetic connection failure")
        if st.session_state.get("malformed_result", False):
            return {"score": 100}
        chosen = {answer["question_id"]: answer for answer in payload["answers"]}
        return {"attempt_id": attempt_id, "assessment_id": 1,
                "score": 50 if chosen else 0, "total_questions": len(st.session_state.fixture_questions),
                "answered_questions": len(chosen), "completed_at": datetime.now(timezone.utc).isoformat(),
                "answers": [{"question_id": q["id"], "prompt": q["prompt"], "options": q["options"],
                             "selected_answer": chosen[q["id"]]["selected_answer"] if q["id"] in chosen else None,
                             "correct_answer": q["options"][0], "explanation": "Synthetic backend explanation",
                             "is_correct": False, "time_taken_seconds": 7 if q["id"] in chosen else None}
                            for q in st.session_state.fixture_questions], "topic_performance": []}

    def get(self, path):
        st.session_state.calls.append(("GET", path))
        raise ApiError(409, "Incomplete")

api = SyntheticApi()
def learning_destination():
    st.text("Synthetic learning-path destination")
destination = st.Page(learning_destination, title="My Learning Path", url_path="learning-path")
st.session_state.learning_path_page = destination
st.navigation([st.Page(lambda: None, title="Assessment", url_path="assessment", default=True), destination])
if st.button("Start next synthetic attempt"):
    _start_assessment(api, 1)
if "assessment_result" in st.session_state:
    _render_result(st.session_state.assessment_result)
elif "assessment_questions" in st.session_state:
    _render_active_assessment(api)
'''


def page(questions=QUESTIONS):
    app = AppTest.from_string(PAGE)
    app.session_state.fixture_questions = deepcopy(questions)
    return app.run()


def test_full_multiline_prompt_and_literal_options_are_visible():
    app = page()
    assert not app.exception
    assert [item.value for item in app.code] == [QUESTIONS[0]["prompt"], *QUESTIONS[0]["options"]]
    assert "Question 1 of 2" in [item.value for item in app.subheader]
    assert app.radio[0].options == ["Not answered", "Option 1", "Option 2"]
    assert not any("Synthetic backend explanation" in item.value for item in app.code)


def test_submission_does_not_emit_unmeasured_question_timing():
    app = page()
    app.radio[0].set_value(1).run()
    app.button[1].click().run()
    assert not app.exception
    assert app.session_state.calls[-1][2] == {
        'answers': [{'question_id': 11, 'selected_answer': QUESTIONS[0]['options'][1]}]
    }


def test_answer_then_unanswered_omits_answer_and_reviews_all_questions():
    app = page()
    app.radio[0].set_value(1).run()
    assert app.session_state.assessment_answers == {11: QUESTIONS[0]["options"][1]}
    app.radio[0].set_value(None).run()
    assert app.session_state.assessment_answers == {}
    assert any("0 answered" in item.value and "2 unanswered" in item.value for item in app.caption)
    app.button[1].click().run()
    assert not app.exception
    assert app.session_state.calls[-1][2] == {"answers": []}
    assert len(app.expander) == 2
    text = [item.value for item in app.code]
    assert QUESTIONS[0]["prompt"] in text and QUESTIONS[1]["prompt"] in text
    assert "Not answered" in text and "Synthetic backend explanation" in text
    assert any(item.proto.page == "learning-path" and not item.proto.external
               for item in app.get("page_link"))


def test_real_option_named_not_answered_does_not_collide_with_sentinel():
    app = page(QUESTIONS[:1])
    app.radio[0].set_value(0).run()
    assert app.session_state.assessment_answers == {11: "Not answered"}
    app.button[1].click().run()
    assert app.session_state.calls[-1][2]["answers"][0]["selected_answer"] == "Not answered"


def test_navigation_and_reruns_keep_answers_with_question_ids():
    app = page()
    app.radio[0].set_value(1).run()
    app.selectbox[0].set_value(1).run()
    app.radio[0].set_value(0).run()
    app.selectbox[0].set_value(0).run()
    assert app.radio[0].value == 1
    app.run()
    assert app.session_state.assessment_answers == {11: QUESTIONS[0]["options"][1], 22: "A"}
    app.selectbox[0].set_value(1).run()
    assert app.radio[0].value == 0


def test_new_attempt_clears_answer_and_widget_state_even_for_same_questions():
    app = page()
    app.radio[0].set_value(1).run()
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state.assessment_attempt_id == 8
    assert app.session_state.assessment_answers == {}
    assert app.radio[0].value is None
    assert app.radio[0].key == "assessment_option_8_11"
    assert "assessment_option_7_11" not in app.session_state


def test_invalid_start_response_preserves_existing_attempt_and_answers():
    app = page()
    app.radio[0].set_value(1).run()
    app.session_state.fixture_questions = []
    app.button[0].click().run()
    assert not app.exception
    assert app.error
    assert app.session_state.assessment_attempt_id == 7
    assert app.session_state.assessment_answers == {11: QUESTIONS[0]["options"][1]}


@pytest.mark.parametrize("number", [0, 1, 2])
def test_zero_one_multiple_active_questions_are_safe(number):
    app = page(QUESTIONS[:number])
    assert not app.exception
    assert len(app.radio) == (1 if number else 0)
    if number == 0:
        assert app.warning and all(button.label != "Submit assessment" for button in app.button)
    else:
        assert len(app.selectbox[0].options) == number


@pytest.mark.parametrize("questions", [None, [{}], [{**QUESTIONS[0], "prompt": " "}],
                                        [{**QUESTIONS[0], "options": []}]])
def test_malformed_question_content_reports_error_without_submit(questions):
    app = page(questions)
    assert not app.exception
    assert app.error and not app.radio
    assert all(button.label != "Submit assessment" for button in app.button)


def test_pending_recovery_keeps_original_payload_and_blocks_new_attempt():
    app = page()
    app.session_state.ambiguous = True
    app.radio[0].set_value(1).run()
    app.button[1].click().run()
    original = deepcopy(app.session_state.assessment_submission_payload)
    assert app.error
    app.run()
    assert not app.radio
    app.button[0].click().run()
    assert app.session_state.assessment_attempt_id == 7
    assert app.session_state.assessment_submission_payload == original
    assert not any(call[0] == "START" for call in app.session_state.calls)
    # Retry the exact retained payload, not a freshly computed elapsed time.
    app.button[2].click().run()
    submissions = [call[2] for call in app.session_state.calls if call[0] == "SUBMIT"]
    assert submissions == [original, original]


def test_malformed_result_does_not_show_score_or_discard_pending_submission():
    app = page()
    app.session_state.malformed_result = True
    app.button[1].click().run()
    assert not app.exception
    assert app.error and not app.metric
    assert "assessment_submission_payload" in app.session_state
    assert "assessment_result" not in app.session_state


def test_no_matching_questions_gives_actionable_selection_guidance():
    app = AppTest.from_string('''
from unittest.mock import patch
from frontend.app_pages import assessment
class SyntheticApi:
    def get(self, path, **kwargs):
        if path == "/subjects":
            return [{"id": 1, "name": "Synthetic subject"}]
        if path in ("/topics", "/questions"):
            return []
        raise AssertionError("No assessment should be started")
with patch.object(assessment, "get_api_client", return_value=SyntheticApi()):
    assessment.render()
''').run()
    assert not app.exception
    assert any("Try All topics" in item.value for item in app.warning)
    assert not app.slider and not app.button

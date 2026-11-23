from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from frontend.services.api_client import ApiClient, ApiError, SessionExpired


def test_unreadable_success_response_recovers_without_another_post(monkeypatch):
    unreadable = Mock(status_code=200, ok=True, content=b"unreadable")
    unreadable.json.side_effect = ValueError("internal parser details")
    readable = Mock(status_code=200, ok=True, content=b"saved")
    readable.json.return_value = {"attempt_id": 7, "score": 50}
    transport = Mock(side_effect=[unreadable, readable])
    monkeypatch.setattr("requests.request", transport)
    assert ApiClient().submit_assessment(7, {"answers": []}) == {"attempt_id": 7, "score": 50}
    assert [call.args[0] for call in transport.call_args_list] == ["POST", "GET"]


@pytest.mark.parametrize("status", [0, 500, 503])
def test_ambiguous_submission_recovers_with_one_read_and_no_write_retry(status):
    api = ApiClient()
    saved = {"attempt_id": 7, "score": 50}
    api.post = Mock(side_effect=ApiError(status, "Submission status unknown"))
    api.get = Mock(return_value=saved)
    payload = {"answers": []}
    assert api.submit_assessment(7, payload) == saved
    api.post.assert_called_once_with("/assessments/7/submit", json=payload)
    api.get.assert_called_once_with("/assessments/attempts/7/result")


def test_failed_recovery_retains_original_error_without_retrying_write():
    api = ApiClient()
    original = ApiError(0, "Backend unavailable")
    api.post = Mock(side_effect=original)
    api.get = Mock(side_effect=ApiError(409, "Incomplete"))
    with pytest.raises(ApiError) as caught:
        api.submit_assessment(7, {"answers": []})
    assert caught.value is original
    assert api.post.call_count == 1 and api.get.call_count == 1


@pytest.mark.parametrize("status", [401, 409, 422])
def test_definitive_submission_errors_are_not_retried_or_hidden(status):
    api = ApiClient()
    api.post = Mock(side_effect=ApiError(status, "Definitive error"))
    api.get = Mock()
    with pytest.raises(ApiError):
        api.submit_assessment(7, {"answers": []})
    api.post.assert_called_once()
    api.get.assert_not_called()


def test_expired_session_during_recovery_propagates():
    api = ApiClient()
    api.post = Mock(side_effect=ApiError(0, "Unknown"))
    api.get = Mock(side_effect=SessionExpired(401, "Sign in again"))
    with pytest.raises(SessionExpired):
        api.submit_assessment(7, {"answers": []})


RECOVERY_PAGE = '''
import streamlit as st
from frontend.app_pages.assessment import _render_active_assessment
from frontend.services.api_client import ApiError

if "initialized" not in st.session_state:
    st.session_state.initialized = True
    st.session_state.assessment_attempt_id = 7
    st.session_state.assessment_questions = []
    st.session_state.assessment_submission_payload = {
        "answers": [{"question_id": 1, "selected_answer": "A", "time_taken_seconds": 7}]
    }
    st.session_state.calls = []

SAVED = {
    "attempt_id": 7, "assessment_id": 1, "score": 50, "total_questions": 1,
    "answered_questions": 1, "completed_at": "2026-01-01T00:00:00Z",
    "answers": [{"question_id": 1, "prompt": "Synthetic prompt?", "options": ["A", "B"],
                 "selected_answer": "A", "correct_answer": "A", "explanation": None,
                 "is_correct": True, "time_taken_seconds": 7}], "topic_performance": []
}

class SyntheticApi:
    def get(self, path):
        st.session_state.calls.append(("GET", path))
        if st.session_state.get("available", False):
            return SAVED
        raise ApiError(409, "Incomplete")

    def submit_assessment(self, attempt_id, payload):
        st.session_state.calls.append(("SUBMIT", attempt_id, payload))
        return SAVED

if "assessment_result" in st.session_state:
    st.metric("Recovered score", f"{st.session_state.assessment_result['score']:.0f}")
else:
    _render_active_assessment(SyntheticApi())
'''


def test_recovery_panel_reads_saved_result_without_starting_or_submitting():
    page = AppTest.from_string(RECOVERY_PAGE).run()
    page.session_state.available = True
    page.button[0].click().run()
    assert not page.exception
    assert page.session_state.calls == [("GET", "/assessments/attempts/7/result")]
    assert page.metric[0].value == "50"
    assert "assessment_submission_payload" not in page.session_state


def test_recovery_panel_preserves_timing_until_explicit_retry():
    page = AppTest.from_string(RECOVERY_PAGE).run()
    page.button[0].click().run()
    assert not page.exception
    assert page.session_state.assessment_submission_payload["answers"][0]["time_taken_seconds"] == 7
    assert len(page.session_state.calls) == 1
    page.button[1].click().run()
    assert not page.exception
    assert page.session_state.calls[1] == ("SUBMIT", 7, {
        "answers": [{"question_id": 1, "selected_answer": "A", "time_taken_seconds": 7}]
    })
    assert page.metric[0].value == "50"

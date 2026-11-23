from copy import deepcopy

from streamlit.testing.v1 import AppTest

from frontend.app_pages import learning_path


STAMP = '2026-01-01T00:00:00Z'
QUESTIONS = [dict(id=qid, topic_id=1, prompt=f'Synthetic prompt {qid}', question_type='mcq',
                  difficulty='medium', options=['A', 'B'], estimated_solving_time_seconds=30)
             for qid in (11, 22)]


class Api:
    completed = False

    def __init__(self):
        self.calls = []

    def get(self, path):
        self.calls.append(('GET', path))
        if path == '/adaptive/learning-path':
            return dict(progress=100 if self.completed else 0, items=[dict(
                id=1, position=1, topic_id=1, topic_name='Synthetic topic', title='Practice topic',
                rationale='Synthetic evidence', activity_type='practice', difficulty='medium',
                status='completed' if self.completed else 'pending', available_questions=2,
                unavailable_reason=None, practice_state='completed' if self.completed else 'in_progress',
                attempt_id=99, result_attempt_id=99 if self.completed else None)])
        if path.endswith('/result'):
            return dict(attempt_id=99, assessment_id=7, score=100, total_questions=2,
                        answered_questions=2, completed_at=STAMP, topic_performance=[], answers=[
                            dict(question_id=q['id'], prompt=q['prompt'], options=q['options'],
                                 selected_answer='A', correct_answer='A', explanation='Synthetic explanation',
                                 is_correct=True, time_taken_seconds=0) for q in QUESTIONS])
        return dict(attempt_id=99, assessment_id=7, started_at=STAMP, questions=deepcopy(QUESTIONS),
                    status='completed' if self.completed else 'in_progress',
                    completed_at=STAMP if self.completed else None, learning_path_item_id=1,
                    result_attempt_id=99 if self.completed else None)

    def post(self, path):
        raise AssertionError('Resume or review must not POST')


SOURCE = '''
import streamlit as st
from frontend.app_pages import assessment, learning_path
def path_page(): learning_path.render()
def attempt_page():
    assessment._ensure_assessment_owner()
    if 'assessment_result' in st.session_state:
        assessment._render_result(st.session_state.assessment_result)
    elif 'assessment_questions' in st.session_state:
        assessment._render_active_assessment(None)
    if st.button('Leave for learning path'): st.switch_page(path)
path=st.Page(path_page, title='Path', default=True)
attempt=st.Page(attempt_page, title='Assessment', url_path='benchmark-assessment')
st.session_state.assessment_page=attempt
st.session_state.learning_path_page=path
st.navigation([path,attempt]).run()
'''


def button(app, label):
    return next(b for b in app.button if b.label == label)


def page(monkeypatch, api=None):
    api = api or Api()
    monkeypatch.setattr(learning_path, 'get_api_client', lambda: api)
    app = AppTest.from_string(SOURCE, default_timeout=15)
    app.session_state.access_token = 'synthetic-student'
    return app.run(), api


def test_leave_discover_resume_preserves_answers_and_position(monkeypatch):
    app, api = page(monkeypatch)
    button(app, 'Resume practice').click().run()
    assert not app.exception and app.session_state.assessment_attempt_id == 99
    app.radio[0].set_value(1).run()
    app.selectbox[0].set_value(1).run()
    app.radio[0].set_value(0).run()
    button(app, 'Leave for learning path').click().run()
    assert any('unfinished practice' in i.value for i in app.info)
    assert not button(app, 'Resume practice').disabled
    button(app, 'Resume practice').click().run()
    assert not app.exception
    assert app.selectbox[0].value == 1 and app.radio[0].value == 0
    assert app.session_state.assessment_answers == {11: 'B', 22: 'A'}
    assert app.session_state.assessment_attempt_id == 99
    assert api.calls.count(('GET', '/assessments/attempts/99')) == 2


def test_session_loss_resumes_same_id_with_clear_unsaved_selection_notice(monkeypatch):
    app, api = page(monkeypatch)
    button(app, 'Resume practice').click().run()
    app.radio[0].set_value(1).run()
    fresh, _ = page(monkeypatch, api)
    button(fresh, 'Resume practice').click().run()
    assert fresh.session_state.assessment_attempt_id == 99
    assert fresh.session_state.assessment_answers == {} and fresh.radio[0].value is None
    assert any('previous browser session were not retained' in i.value for i in fresh.info)


def test_other_draft_requires_explicit_discard_and_pending_payload_cannot_be_overwritten(monkeypatch):
    app, api = page(monkeypatch)
    app.session_state.assessment_attempt_id = 77
    app.session_state.assessment_questions = deepcopy(QUESTIONS)
    app.session_state.assessment_answers = {11: 'B'}
    app.run()
    assert button(app, 'Resume practice').disabled
    assert ('GET', '/assessments/attempts/99') not in api.calls
    app.checkbox[0].check().run()
    button(app, 'Resume practice').click().run()
    assert app.session_state.assessment_attempt_id == 99
    assert app.session_state.assessment_answers == {}
    button(app, 'Leave for learning path').click().run()
    original = {'answers': [{'question_id': 11, 'selected_answer': 'B'}]}
    app.session_state.assessment_submission_payload = deepcopy(original)
    app.run()
    button(app, 'Resume practice').click().run()
    assert not app.exception
    assert app.session_state.assessment_submission_payload == original
    assert button(app, 'Check saved result') and button(app, 'Retry same submission')


def test_pending_other_attempt_blocks_resume_and_student_change_clears_it(monkeypatch):
    app, api = page(monkeypatch)
    app.session_state.assessment_attempt_id = 77
    app.session_state.assessment_questions = deepcopy(QUESTIONS)
    app.session_state.assessment_answers = {11: 'B'}
    app.session_state.assessment_submission_payload = {'answers': [{'question_id': 11, 'selected_answer': 'B'}]}
    app.run()
    assert button(app, 'Resume practice').disabled and not app.checkbox
    app.session_state.access_token = 'another-synthetic-student'
    app.run()
    assert 'assessment_submission_payload' not in app.session_state
    assert 'assessment_answers' not in app.session_state
    assert not button(app, 'Resume practice').disabled


def test_completed_item_reviews_backend_result_without_a_write(monkeypatch):
    api = Api()
    api.completed = True
    app, _ = page(monkeypatch, api)
    assert not any(b.label in ('Start practice', 'Resume practice') for b in app.button)
    button(app, 'Review result').click().run()
    assert not app.exception and len(app.expander) == 2
    assert app.session_state.assessment_result['attempt_id'] == 99
    assert ('GET', '/assessments/attempts/99/result') in api.calls

from copy import deepcopy

import pytest
from streamlit.testing.v1 import AppTest

from frontend.app_pages import tutor
from frontend.services.api_client import ApiError, SessionExpired


STAMP = '2026-01-01T00:00:00Z'


class SyntheticApi:
    def __init__(self):
        self.sessions = []
        self.messages = {}
        self.posts = []
        self.error = None
        self.read_error = None
        self.malformed = False

    def get(self, path):
        if self.read_error:
            raise self.read_error
        if path == '/chat/sessions':
            return deepcopy(self.sessions)
        return deepcopy(self.messages[int(path.split('/')[3])])

    def add_session(self, title):
        sid = len(self.sessions) + 1
        session = dict(id=sid, title=title, created_at=STAMP, updated_at=STAMP)
        self.sessions.append(session)
        self.messages[sid] = []
        return deepcopy(session)

    def add_pair(self, sid, text):
        mid = len(self.messages[sid]) + 1
        self.messages[sid].extend([
            dict(id=mid, session_id=sid, role='user', content=text, created_at=STAMP),
            dict(id=mid + 1, session_id=sid, role='assistant', content='Synthetic saved reply', created_at=STAMP),
        ])

    def post(self, path, json):
        self.posts.append((path, deepcopy(json)))
        if path == '/chat/sessions':
            return self.add_session(json['title'])
        if self.error:
            raise self.error
        if self.malformed:
            return {'answer': 'Incomplete response'}
        sid = int(path.split('/')[3])
        self.add_pair(sid, json['message'])
        return dict(session_id=sid, user_message_id=1, assistant_message_id=2,
                    answer='Synthetic saved reply', suggested_actions=[], context_topic_ids=[], created_at=STAMP)


def page(monkeypatch, api=None, source=None):
    api = api or SyntheticApi()
    monkeypatch.setattr(tutor, 'get_api_client', lambda: api)
    app = AppTest.from_string(source or 'from frontend.app_pages.tutor import render\nrender()', default_timeout=15)
    app.session_state.access_token = 'synthetic-student-one'
    return app.run(), api


def button(app, label):
    return next(b for b in app.button if b.label == label)


def send(app, text='Explain loops'):
    app.text_area[0].set_value(text).run()
    return button(app, 'Send message').click().run()


def test_empty_history_has_main_area_controls_without_creating_conversations(monkeypatch):
    app, api = page(monkeypatch)
    app.run()
    assert not app.exception
    assert app.text_area[0].label == 'Your message'
    assert [s.label for s in app.selectbox] == ['Conversation history', 'Tutor mode']
    assert button(app, 'New conversation') and button(app, 'Send message').disabled
    assert not app.sidebar.button and not app.sidebar.selectbox
    button(app, 'New conversation').click().run()
    assert api.posts == []


def test_mode_selected_before_successful_send_and_suggestions_only_fill(monkeypatch):
    app, api = page(monkeypatch)
    app.selectbox[1].set_value('programming').run()
    button(app, 'Explain a concept').click().run()
    assert app.text_area[0].value == tutor.PROMPTS[0][1]
    assert api.posts == []
    button(app, 'Send message').click().run()
    assert not app.exception
    assert len(api.posts) == 2
    assert api.posts[-1][1] == {'message': tutor.PROMPTS[0][1], 'mode': 'programming'}
    assert len(app.chat_message) == 2
    assert app.text_area[0].value == '' and app.selectbox[1].value == 'programming'
    app.run()
    assert len(api.posts) == 2


def test_history_switching_preserves_separate_drafts(monkeypatch):
    api = SyntheticApi()
    api.add_session('First')
    api.add_session('Second')
    api.add_pair(1, 'First history')
    api.add_pair(2, 'Second history')
    app, _ = page(monkeypatch, api)
    app.selectbox[0].set_value(1).run()
    app.text_area[0].set_value('First private draft').run()
    app.selectbox[0].set_value(2).run()
    assert app.text_area[0].value == ''
    assert 'Second history' in [m.value for m in app.markdown]
    assert 'First history' not in [m.value for m in app.markdown]
    app.text_area[0].set_value('Second draft').run()
    app.selectbox[0].set_value(1).run()
    assert app.text_area[0].value == 'First private draft'
    button(app, 'New conversation').click().run()
    assert app.text_area[0].value == '' and not app.chat_message


@pytest.mark.parametrize('status,detail', list(tutor.ROLLED_BACK))
def test_confirmed_rollback_preserves_draft_and_requires_explicit_send(monkeypatch, status, detail):
    app, api = page(monkeypatch)
    api.error = ApiError(status, detail)
    send(app)
    assert not app.exception and app.text_area[0].value == 'Explain loops'
    assert any('no message was saved' in e.value for e in app.error)
    app.run()
    assert len(api.posts) == 2
    api.error = None
    button(app, 'Send message').click().run()
    assert len(api.sessions) == 1 and len(api.posts) == 3
    assert app.text_area[0].value == ''


@pytest.mark.parametrize('failure', ['timeout', 'unreadable', 'unknown_503', 'malformed_success'])
def test_uncertain_delivery_keeps_draft_and_refresh_never_resends(monkeypatch, failure):
    app, api = page(monkeypatch)
    if failure == 'malformed_success':
        api.malformed = True
    else:
        api.error = ApiError({'timeout': 0, 'unreadable': 502, 'unknown_503': 503}[failure], 'Synthetic transport failure')
    send(app)
    assert not app.exception and app.text_area[0].value == 'Explain loops'
    assert button(app, 'Send message').disabled
    assert any('Delivery is uncertain' in w.value for w in app.warning)
    button(app, 'Refresh history').click().run()
    assert len(api.posts) == 2 and app.text_area[0].value == 'Explain loops'
    # Simulate a late persisted response; reconciliation is a GET, not another POST.
    api.add_pair(1, 'Explain loops')
    button(app, 'Refresh history').click().run()
    assert not app.exception and len(api.posts) == 2
    assert app.text_area[0].value == '' and len(app.chat_message) == 2
    assert any('saved reply was found' in s.value for s in app.success)


def test_uncertain_conversation_creation_is_not_repeated(monkeypatch):
    app, api = page(monkeypatch)
    original = api.post
    def lost_response(path, json):
        original(path, json)
        raise ApiError(0, 'Synthetic lost creation response')
    api.post = lost_response
    send(app)
    button(app, 'Refresh history').click().run()
    assert len(api.sessions) == 1 and len(api.posts) == 1
    assert app.text_area[0].value == 'Explain loops'
    assert button(app, 'Send message').disabled


def test_backend_unavailability_keeps_controls_and_draft(monkeypatch):
    app, api = page(monkeypatch)
    app.text_area[0].set_value('Keep this draft').run()
    api.read_error = ApiError(0, 'Synthetic offline')
    app.run()
    assert not app.exception and app.text_area[0].value == 'Keep this draft'
    assert button(app, 'Send message').disabled and app.error
    assert len(app.selectbox) == 2


def test_student_change_and_central_expiry_logout_clear_tutor_state(monkeypatch):
    source = '''
import streamlit as st
from frontend.app_pages.tutor import render
from frontend.components.layout import run_page
from frontend.services.auth_state import logout
if st.button('Explicit logout'): logout()
run_page(render)
'''
    app, api = page(monkeypatch, source=source)
    app.text_area[0].set_value('Student one private draft').run()
    app.session_state.access_token = 'synthetic-student-two'
    app.run()
    assert app.text_area[0].value == '' and app.session_state.tutor_drafts == {}
    app.text_area[0].set_value('Student two draft').run()
    api.read_error = SessionExpired(401, 'Expired')
    app.run()
    assert not app.exception and 'tutor_drafts' not in app.session_state
    assert 'access_token' not in app.session_state
    assert 'expired' in app.session_state.auth_notice
    api.read_error = None
    app.session_state.access_token = 'synthetic-student-three'
    app.run()
    app.text_area[0].set_value('Third draft').run()
    button(app, 'Explicit logout').click().run()
    assert 'access_token' not in app.session_state and 'tutor_drafts' not in app.session_state


def test_unauthenticated_direct_render_does_not_fetch_private_data(monkeypatch):
    api = SyntheticApi()
    monkeypatch.setattr(tutor, 'get_api_client', lambda: (_ for _ in ()).throw(AssertionError('Fetched before sign in')))
    app = AppTest.from_string('from frontend.app_pages.tutor import render\nrender()').run()
    assert not app.exception and app.info and not app.text_area

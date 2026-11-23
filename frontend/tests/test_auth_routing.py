from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from frontend.services.api_client import ApiClient, ApiError, SessionExpired
from frontend.services.auth_state import safe_destination


@pytest.mark.parametrize('value',['https://example.com','//example.com','../profile',None,'unknown'])
def test_redirect_allowlist(value):
    assert safe_destination(value)=='dashboard'


def test_invalid_login_is_not_session_expiry(monkeypatch):
    monkeypatch.setattr('requests.request',Mock(return_value=Mock(status_code=401)))
    with pytest.raises(ApiError,match='Invalid email or password') as error:
        ApiClient().post('/auth/login',json={})
    assert not isinstance(error.value,SessionExpired)
    with pytest.raises(SessionExpired):
        ApiClient().get('/students/me')


def test_direct_route_gates_data_and_success_returns_to_intended_page(monkeypatch):
    from frontend.app_pages import learning_path
    from frontend.services.api_client import ApiClient
    from pathlib import Path
    protected=Mock()
    monkeypatch.setattr(learning_path,'render',protected)
    login=Mock(side_effect=[ApiError(401,'Invalid email or password'),{'access_token':'synthetic-token'}])
    monkeypatch.setattr(ApiClient,'post',login)
    source=Path('frontend/app.py').read_text(encoding='utf-8') + "\nif st.button('Open protected route'): st.switch_page(pages['learning-path'])\n"
    app=AppTest.from_string(source).run()
    app.button[-1].click().run()
    assert not app.exception and protected.call_count==0
    assert app.session_state.pending_destination=='learning-path'
    app.text_input[0].set_value('synthetic@example.com')
    app.text_input[1].set_value('synthetic-password')
    app.button[0].click().run()
    assert app.error and protected.call_count==0
    assert app.session_state.pending_destination=='learning-path'
    app.session_state.assessment_answers={1:'old student'}
    app.button[0].click().run()
    assert not app.exception and protected.call_count==1
    assert 'assessment_answers' not in app.session_state
    assert 'pending_destination' not in app.session_state


def test_expiry_and_logout_clear_student_state():
    source='''
import streamlit as st
from frontend.services.auth_state import expire_session, logout
if not st.session_state.get('initialized'):
    st.session_state.initialized=True
    st.session_state.access_token='synthetic-token'
    st.session_state.current_page='learning-path'
    st.session_state.assessment_submission_payload={'answers':[1]}
if st.button('Expire'): expire_session()
if st.button('Logout'): logout()
'''
    # A standalone transition harness intentionally stops before the rerun would
    # initialize its synthetic state again.
    source=source.replace("if not st.session_state.get('initialized'):","if 'access_token' not in st.session_state and 'auth_notice' not in st.session_state:")
    app=AppTest.from_string(source).run()
    app.button[0].click().run()
    assert app.session_state.pending_destination=='learning-path'
    assert 'access_token' not in app.session_state and 'assessment_submission_payload' not in app.session_state
    app.button[1].click().run()
    assert 'pending_destination' not in app.session_state


@pytest.mark.parametrize('destination',[
    'dashboard','benchmark-assessment','learning-path','dsa-practice','ai-tutor','analytics','profile','settings'])
def test_every_known_route_is_gated_before_backend_calls(monkeypatch,destination):
    from pathlib import Path
    from frontend.services.api_client import ApiClient
    monkeypatch.setattr(ApiClient,'get',Mock(side_effect=AssertionError('Protected data fetched')))
    source=Path('frontend/app.py').read_text(encoding='utf-8')
    source += f"\nif st.button('Visit protected'): st.switch_page(pages[{destination!r}])\n"
    app=AppTest.from_string(source).run()
    app.button[-1].click().run()
    assert not app.exception
    assert app.session_state.pending_destination==destination
    assert app.text_input[0].label=='Email'

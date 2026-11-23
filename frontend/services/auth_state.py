"""In-memory authentication transitions; no browser credential persistence."""
import streamlit as st

PROTECTED = frozenset({'dashboard','benchmark-assessment','learning-path','dsa-practice',
                       'ai-tutor','analytics','profile','settings'})


def safe_destination(value):
    return value if isinstance(value, str) and value in PROTECTED else 'dashboard'


def expire_session():
    destination = safe_destination(st.session_state.get('current_page'))
    st.session_state.clear()
    st.session_state.pending_destination = destination
    st.session_state.auth_notice = 'Your session expired. Sign in again to continue. Unsaved answers are no longer available.'
    st.rerun()


def logout():
    st.session_state.clear()
    st.session_state.auth_notice = 'You signed out. Sign in to continue.'
    st.session_state.logout_redirect = True
    st.rerun()


def signed_in(token):
    destination = safe_destination(st.session_state.get('pending_destination'))
    st.session_state.clear()
    st.session_state.access_token = token
    st.session_state.auth_return = destination
    st.rerun()

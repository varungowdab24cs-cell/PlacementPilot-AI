import sys
from pathlib import Path

import streamlit as st

# Streamlit executes this file as a script, so make the repository package
# importable when launched with the documented `streamlit run` command.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from frontend.components.layout import apply_theme, run_page
from frontend.app_pages import (
    analytics,
    assessment,
    dashboard,
    dsa_practice,
    learning_path,
    login,
    profile,
    settings,
    tutor,
)

st.set_page_config(
    page_title="PlacementPilot AI",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_theme()


from frontend.services.auth_state import logout, safe_destination


def _guarded(page_id, renderer):
    def render_page():
        st.session_state.current_page = page_id
        if not st.session_state.get('access_token'):
            st.session_state.pending_destination = page_id
            run_page(login.render)
            return
        run_page(renderer)
    return render_page


routes = [
    ('dashboard', 'Dashboard', dashboard.render, 'dashboard'),
    ('benchmark-assessment', 'Benchmark Assessment', assessment.render, 'assignment'),
    ('learning-path', 'My Learning Path', learning_path.render, 'route'),
    ('dsa-practice', 'DSA Practice', dsa_practice.render, 'code'),
    ('ai-tutor', 'AI Placement Tutor', tutor.render, 'forum'),
    ('analytics', 'My Analytics', analytics.render, 'analytics'),
    ('profile', 'Student Profile', profile.render, 'person'),
    ('settings', 'Settings', settings.render, 'settings'),
]
pages = {page_id: st.Page(_guarded(page_id, renderer), title=title,
                        icon=f':material/{icon}:', url_path=page_id, default=page_id=='dashboard')
         for page_id, title, renderer, icon in routes}
sign_in_page = st.Page(login.render, title='Sign in', url_path='sign-in')
authenticated = bool(st.session_state.get('access_token'))
# Keep known paths registered even when logged out; the renderer gates data.
navigation = st.navigation([*pages.values(), sign_in_page], position='sidebar' if authenticated else 'hidden')
st.session_state.assessment_page = pages['benchmark-assessment']
st.session_state.learning_path_page = pages['learning-path']
if st.session_state.pop('logout_redirect', False):
    st.switch_page(sign_in_page)
if authenticated:
    with st.sidebar:
        st.markdown(
            '<div class="brand-lockup"><div class="brand-mark">PP</div>'
            '<div><div class="brand-name">PlacementPilot</div>'
            '<div class="brand-caption">adaptive preparation</div></div></div>',
            unsafe_allow_html=True,
        )
        st.caption('Workspace')
        st.divider()
        st.caption('Account')
        if st.button('Sign out', width='stretch'):
            logout()
    if 'auth_return' in st.session_state:
        destination = safe_destination(st.session_state.pop('auth_return'))
        st.switch_page(pages[destination])
    if navigation == sign_in_page:
        st.switch_page(pages['dashboard'])
navigation.run()

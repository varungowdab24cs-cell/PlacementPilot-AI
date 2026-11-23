from streamlit.testing.v1 import AppTest

PAGE = '''
import streamlit as st
from unittest.mock import patch
from frontend.app_pages import learning_path
from frontend.services.api_client import ApiError, SessionExpired
def destination(): pass
st.session_state.assessment_page=st.Page(destination,title='Assessment',url_path='benchmark-assessment')
st.navigation([st.Page(lambda:None,title='Path',default=True),st.session_state.assessment_page])
class Api:
    def post(self,path):
        return {'attempt_id':99,'assessment_id':7,'started_at':'2026-01-01T00:00:00Z',
                'questions':[{'id':4,'topic_id':1,'prompt':'Synthetic practice?',
                'question_type':'mcq','difficulty':'medium','options':['A','B'],
                'estimated_solving_time_seconds':30}]}
    def get(self,path):
        mode=st.session_state.get('mode','new')
        if mode=='new': raise ApiError(404,'No path')
        if mode=='expired': raise SessionExpired(401,'Sign in')
        if mode=='failure': raise ApiError(0,'Backend unavailable')
        return {'progress':0,'items':[{'id':1,'position':1,'title':'Practice loops','topic_name':'Loops',
            'activity_type':'practice','difficulty':'medium','rationale':'Insufficient evidence','status':'pending',
            'available_questions':2 if mode=='ready' else 0,
            'unavailable_reason':None if mode=='ready' else 'No matching MCQs'}]}
with patch.object(learning_path,'get_api_client',return_value=Api()):
    try: learning_path.render()
    except ApiError as error: st.error(error.detail)
'''


def test_new_student_guidance_and_internal_navigation():
    page=AppTest.from_string(PAGE).run()
    assert not page.exception
    assert any('Benchmark' in item.value for item in page.info)
    assert page.get('page_link')[0].proto.page=='benchmark-assessment'


def test_availability_and_errors_are_distinct():
    for mode in ('ready','unavailable','expired','failure'):
        page=AppTest.from_string(PAGE)
        page.session_state.mode=mode
        page.run()
        assert not page.exception
        if mode=='ready': assert page.button[0].label=='Start practice'
        elif mode=='unavailable': assert page.info and not page.button
        else: assert page.error and not page.button


def test_launch_reuses_clean_assessment_session():
    page=AppTest.from_string(PAGE)
    page.session_state.mode='ready'
    page.session_state.assessment_answers={123:'stale'}
    page.run()
    page.button[0].click().run()
    assert not page.exception
    assert page.session_state.assessment_attempt_id==99
    assert page.session_state.assessment_answers=={}
    assert page.session_state.assessment_questions[0]['id']==4
    assert page.session_state.path_practice_active is True


def test_rejected_practice_has_explicit_exit_but_ambiguous_payload_is_retained():
    source='''
import streamlit as st
from frontend.app_pages.assessment import _render_submission_recovery
if not st.session_state.get('initialized'):
    st.session_state.initialized=True
    st.session_state.assessment_submission_payload={'answers':[]}
    st.session_state.path_practice_active=True
if 'assessment_submission_payload' in st.session_state:
    _render_submission_recovery(None)
else:
    st.success('Left incomplete practice')
'''
    page=AppTest.from_string(source).run()
    assert len(page.button)==2
    page.run()
    assert page.session_state.assessment_submission_payload=={'answers':[]}
    page.session_state.path_practice_rejected=True
    page.run()
    page.button[2].click().run()
    assert not page.exception and page.success
    assert 'assessment_submission_payload' not in page.session_state

from copy import deepcopy
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from frontend.app_pages import dsa_practice
from frontend.services.api_client import ApiError, SessionExpired


PROBLEM = dict(id=7, title='Synthetic array task', platform='codechef', topic_id=4, topic_name='Arrays',
    subject_id=2, subject_name='Data Structures', difficulty='easy', official_url='https://www.codechef.com/problems/RAINBOWA',
    description='Synthetic test metadata', prerequisite_topic_ids=[], recommended_company_categories=[],
    difficulty_source='editorial', verification_status='title_only_js_required',
    recommendation_reason='Insufficient assessment evidence; easy introductory practice is a starting recommendation, not a diagnosis of weakness.')
PAGE = '''
import streamlit as st
from frontend.app_pages.dsa_practice import render
from frontend.services.api_client import SessionExpired
try: render()
except SessionExpired: st.error('Sign in again')
'''


class Api:
    def __init__(self, *, empty=False, no_matches=False, error=None, send_error=False):
        self.empty, self.no_matches, self.error, self.send_error = empty, no_matches, error, send_error
        self.calls = []

    def get(self, path, params=None):
        self.calls.append(('GET', path, deepcopy(params)))
        if path == '/dsa/practice/stats':
            return dict(solved=1, need_help=0, attempted=0, average_solving_time_seconds=None)
        if path == '/dsa/practice/history':
            return [dict(resource_id=7, outcome='solved', solving_time_seconds=None,
                         completion_source='self_reported', verified=False)]
        if path == '/dsa/problems': return [] if self.empty else [deepcopy(PROBLEM)]
        if self.error: raise self.error
        return [] if self.no_matches else [deepcopy(PROBLEM)]

    def post(self, path, json=None):
        self.calls.append(('POST', path, deepcopy(json)))
        if self.send_error: raise ApiError(0,'timeout')
        return dict(id=1, verified=False)


def test_named_topics_reason_link_and_no_writes_on_render():
    api = Api()
    with patch.object(dsa_practice,'get_api_client',return_value=api):
        page = AppTest.from_string(PAGE).run()
        assert not page.exception
        topic = next(item for item in page.selectbox if item.label == 'Topic')
        assert 'Data Structures / Arrays' in topic.options
        assert not any(item.label.startswith('Topic ID') for item in page.text_input)
        assert page.get('link_button')[0].proto.url == PROBLEM['official_url']
        assert any('starting recommendation' in item.value for item in page.markdown)
        assert any('editorial normalized estimate' in item.value for item in page.caption)
        assert page.dataframe[0].value.iloc[0]['Verified'] == 'No'
        assert any(item.value == 'Read the full problem statement on CodeChef.' for item in page.caption)
        assert any(item.label == 'Listing details' for item in page.expander)
        assert any(item.value == 'Page title checked; full statement not reviewed.' for item in page.caption)
        page.run()
    assert all(call[0]=='GET' for call in api.calls)


def test_legacy_codeforces_is_not_a_discovery_choice_or_report_form():
    class LegacyApi(Api):
        def get(self, path, params=None):
            result = super().get(path, params)
            if path in ('/dsa/problems', '/dsa/problems/recommendations'):
                return [dict(PROBLEM, id=99, platform='codeforces', topic_id=99,
                             topic_name='Retired topic', title='Historical Codeforces task',
                             official_url='https://codeforces.com/problemset/problem/1/A'), *result]
            if path == '/dsa/practice/history':
                return [dict(resource_id=99, outcome='solved', solving_time_seconds=0,
                             completion_source='self_reported', verified=False)]
            return result
    api = LegacyApi()
    with patch.object(dsa_practice, 'get_api_client', return_value=api):
        page = AppTest.from_string(PAGE)
        page.session_state.dsa_platform = 'codeforces'
        page.session_state.dsa_topic = 99
        page.run()
        assert not page.exception
        platform = next(item for item in page.selectbox if item.label == 'Platform')
        assert platform.options == ['All', 'leetcode', 'codechef'] and platform.value == 'All'
        assert any('Platform reset to All' in item.value for item in page.info)
        assert not any('Retired topic' in option for item in page.selectbox for option in item.options)
        assert len(page.get('link_button')) == 1
        assert page.get('link_button')[0].proto.url == PROBLEM['official_url']
        assert page.dataframe[0].value.iloc[0]['Resource'] == 99
        page.run()
        assert not page.exception
    assert all(call[0] == 'GET' for call in api.calls)


def test_filters_are_sent_and_history_visible_with_empty_results():
    api = Api(no_matches=True)
    with patch.object(dsa_practice,'get_api_client',return_value=api):
        page = AppTest.from_string(PAGE).run()
        next(item for item in page.selectbox if item.label=='Platform').select('codechef').run()
        next(item for item in page.selectbox if item.label=='Difficulty').select('hard').run()
        next(item for item in page.selectbox if item.label=='Topic').select(4).run()
    assert not page.exception and page.dataframe
    assert any('selected filters' in item.value for item in page.info)
    assert api.calls[-1] == ('GET','/dsa/problems/recommendations', dict(limit=30,platform='codechef',difficulty='hard',topic_id=4))


def test_empty_catalog_backend_error_and_expiry_are_distinct():
    for api, expected, element in [(Api(empty=True),'catalog is empty','info'),
        (Api(error=ApiError(503,'private')),'could not be loaded','error'),
        (Api(error=SessionExpired(401,'expired')),'Sign in again','error')]:
        with patch.object(dsa_practice,'get_api_client',return_value=api):
            page = AppTest.from_string(PAGE).run()
        assert not page.exception
        assert any(expected in item.value for item in page.get(element))
        assert page.dataframe  # Already owned history stays present on catalog/filter failures.


def test_failed_outcome_is_not_automatically_retried():
    api = Api(send_error=True)
    with patch.object(dsa_practice,'get_api_client',return_value=api):
        page = AppTest.from_string(PAGE).run()
        next(button for button in page.button if button.label=='Save outcome').click().run()
        assert any('may already be saved' in item.value for item in page.warning)
        next(button for button in page.button if button.label=='Refresh history').click().run()
    assert not page.exception
    posts = [call for call in api.calls if call[0]=='POST']
    assert len(posts)==1 and posts[0][1]=='/dsa/problems/7/attempts'

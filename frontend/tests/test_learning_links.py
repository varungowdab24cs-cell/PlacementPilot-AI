from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from frontend.app_pages import learning_path
from frontend.services.api_client import ApiError, SessionExpired


RESOURCE = dict(id=42, subject_id=1, subject_name='Python Programming', topic_id=10,
                topic_name='Loops', title='For loops', provider='Python documentation',
                url='https://docs.python.org/3.12/tutorial/controlflow.html#for-statements',
                resource_type='learning_link', description='Sequence iteration and range.', verified_on='2026-11-23')


class Api:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        if path == '/adaptive/learning-path':
            return dict(progress=0, items=[dict(id=n, topic_id=10, topic_name='Loops', position=n,
                title='Practice loops', activity_type='practice', difficulty='easy', rationale='Build evidence',
                status='pending', available_questions=4) for n in (1, 2)])
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


PAGE = '''
import streamlit as st
from frontend.app_pages.learning_path import render
from frontend.services.api_client import SessionExpired
try: render()
except SessionExpired: st.error('Sign in again')
'''


def test_matching_links_deduplicated_and_practice_preserved():
    api = Api([RESOURCE])
    with patch.object(learning_path, 'get_api_client', return_value=api):
        page = AppTest.from_string(PAGE).run()
    assert not page.exception
    assert api.calls.count('/topics/10/resources') == 1
    assert len(page.get('link_button')) == 2
    assert all(link.proto.url == RESOURCE['url'] for link in page.get('link_button'))
    assert all(button.label == 'Start practice' for button in page.button)
    assert any('Python documentation' in text.value for text in page.text)
    assert any('not tracked' in caption.value for caption in page.caption)


def test_empty_failure_expiry_and_unsafe_content():
    cases = [([], 'No curated', 'caption'), (ApiError(503, 'private failure'), 'could not be loaded', 'warning'),
             (SessionExpired(401, 'expired'), 'Sign in again', 'error'),
             ([dict(RESOURCE, url='javascript:alert(1)')], 'invalid data', 'warning'),
             ([dict(RESOURCE, topic_id=99)], 'invalid data', 'warning')]
    for response, expected, element in cases:
        with patch.object(learning_path, 'get_api_client', return_value=Api(response)):
            page = AppTest.from_string(PAGE).run()
        assert not page.exception
        assert any(expected in text.value for text in page.get(element))
        assert not page.get('link_button')

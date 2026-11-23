from copy import deepcopy

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize('page', ['dashboard', 'analytics'])
@pytest.mark.parametrize('evidence', [False, True])
def test_metric_labels_scope_and_empty_states(monkeypatch, page, evidence):
    metrics = dict(overall_score=81.25 if evidence else None,
                   observed_accuracy=75 if evidence else None,
                   classified_topics=int(evidence), assessed_topics=int(evidence),
                   available_topics=6, correct_answers=6 if evidence else 0,
                   assessed_questions=8 if evidence else 0, completed_attempts=2 if evidence else 0,
                   completed_mcq_activities=int(evidence), topics=[])
    responses = {
        '/adaptive/mastery': metrics, '/students/me': {'full_name': 'Synthetic'},
        '/adaptive/weak-topics': [], '/adaptive/recommendations': [], '/subjects': [],
        '/topics': [], '/assessments': [], '/assessments/history': [],
        '/dsa/practice/stats': {'solved': 0},
        '/research/student-analytics': {'assessment_history': [{
            'assessment_title': 'Synthetic', 'score': 75, 'answered_questions': 3,
            'total_questions': 4, 'completion_rate': 75,
            'average_time_taken_seconds': 999}], 'topic_mastery_history': []} if evidence else {},
    }
    class Api:
        def get(self, path):
            return deepcopy(responses[path])
    monkeypatch.setattr(f'frontend.app_pages.{page}.get_api_client', lambda: Api())
    app = AppTest.from_string(f'from frontend.app_pages.{page} import render\nrender()', default_timeout=15).run()
    assert not app.exception
    markup = '\n'.join(item.value for item in app.markdown)
    captions = '\n'.join(item.value for item in app.caption)
    assert 'Estimated mastery' in markup and 'Observed accuracy' in markup
    assert 'Overall mastery' not in markup
    assert f"{6 if evidence else 0} correct / {8 if evidence else 0} assessed" in captions
    assert '6 catalog topics have MCQs' in captions
    assert 'not correctness or demonstrated mastery' in captions
    if evidence:
        assert '81%' in markup and '75%' in markup
        assert not app.info or not any('Insufficient evidence' in item.value for item in app.info)
    else:
        assert any('Unavailable mastery is not zero performance' in item.value for item in app.info)
    if page == 'analytics' and evidence:
        frame = app.dataframe[0].value
        assert 'Avg. question time' not in frame.columns
        assert frame.iloc[0]['Answered / assessed'] == '3 / 4'

import streamlit as st
from pydantic import ValidationError
from backend.app.schemas.assessment import AssessmentAttemptRead
from backend.app.schemas.learning_resource import LearningResourceRead

from frontend.components.formatting import percentage
from frontend.components.layout import page_header
from frontend.services.api_client import ApiError, SessionExpired, get_api_client


def render() -> None:
    from frontend.app_pages.assessment import _ensure_assessment_owner
    _ensure_assessment_owner()
    api = get_api_client()
    page_header("My learning path", "Follow a focused sequence built from your topic-level evidence.")
    if st.session_state.get('path_practice_feedback'):
        st.success(st.session_state.path_practice_feedback)
    if 'assessment_submission_payload' in st.session_state or 'assessment_questions' in st.session_state:
        st.info('Continue your current assessment, or explicitly discard its unsaved answers before switching. Pending submissions must be recovered first.')
        if 'assessment_page' in st.session_state:
            st.page_link(st.session_state.assessment_page, label='Continue current assessment')
    try:
        path = api.get("/adaptive/learning-path")
    except SessionExpired:
        raise
    except ApiError as exc:
        if exc.status_code == 404:
            st.info(exc.detail + " Open Benchmark Assessment to begin or continue preparation.")
            if 'assessment_page' in st.session_state:
                st.page_link(st.session_state.assessment_page, label='Start benchmark assessment')
            return
        raise
    st.progress(path["progress"] / 100, text=f"{percentage(path['progress'])} complete")
    st.caption(path.get("description") or "")
    if not path.get("items"):
        st.info("There are no activities in the active learning path.")
        return
    unfinished = [item for item in path['items'] if item.get('practice_state') == 'in_progress']
    if unfinished:
        st.info(f"{len(unfinished)} unfinished practice activity(s). Listed first so you can resume the same saved attempt.")
    ordered = unfinished + [item for item in path['items'] if item not in unfinished]
    resource_cache = {}  # Request-local: never reuse student data across sessions.
    for item in ordered:
        status = "✅" if item["status"] == "completed" else "○"
        with st.container(border=True):
            st.markdown(f"**{status} {item['position']}. {item['title']}**")
            st.caption(
                f"{item['topic_name']} · {item['activity_type']} · {item['difficulty']}"
            )
            st.write(item["rationale"])
            _render_learning_links(api, item, resource_cache)
            state = item.get('practice_state', 'not_started')
            attempt_id = item.get('attempt_id')
            current = st.session_state.get('assessment_attempt_id')
            different = current is not None and current != attempt_id
            pending_other = 'assessment_submission_payload' in st.session_state and (different or attempt_id is None)
            replace = False
            if different and 'assessment_questions' in st.session_state and not pending_other:
                replace = st.checkbox('Discard my current unsaved assessment answers before opening this activity',
                                      key=f"path_replace_{item['id']}")
            blocked = pending_other or (different and 'assessment_questions' in st.session_state and not replace)
            if state == 'completed' and item.get('result_attempt_id'):
                if st.button('Review result', key=f"path_review_{item['id']}", disabled=blocked):
                    from frontend.app_pages.assessment import _review_path_result
                    _review_path_result(api, item['result_attempt_id'], replace=replace,
                                        navigate=st.session_state.get('assessment_page'))
            elif state == 'in_progress' and attempt_id:
                st.caption('In progress · same saved attempt. Unsaved selections survive internal navigation only, not browser-session loss.')
                if st.button('Resume practice', key=f"path_resume_{item['id']}", disabled=blocked):
                    try:
                        saved = AssessmentAttemptRead.model_validate(
                            api.get(f'/assessments/attempts/{attempt_id}')
                        ).model_dump(mode='json')
                    except (ValidationError, TypeError):
                        raise ApiError(502, 'The saved practice response is invalid. Your draft is kept.') from None
                    if saved.get('attempt_id') != attempt_id or saved.get('learning_path_item_id') != item['id']:
                        raise ApiError(502, 'The saved practice response did not match this activity. Your draft is kept.')
                    from frontend.app_pages.assessment import _resume_path_attempt, _review_path_result
                    if saved.get('status') == 'completed':
                        _review_path_result(api, attempt_id, replace=replace,
                                            navigate=st.session_state.get('assessment_page'))
                    elif saved.get('status') == 'in_progress':
                        _resume_path_attempt(saved, replace=replace, navigate=st.session_state.get('assessment_page'))
                    else:
                        raise ApiError(502, 'The saved practice status is invalid. Your draft is kept.')
            elif item["status"] != "completed":
                if item.get('unavailable_reason'):
                    st.info(item['unavailable_reason'])
                elif item.get('available_questions', 0):
                    st.caption(f"{min(4, item['available_questions'])} matching questions. Answer every question to finish; correctness is scored separately.")
                    if st.button('Start practice', key=f"path_start_{item['id']}", disabled=blocked):
                        started = api.post(f"/adaptive/learning-path/items/{item['id']}/start")
                        from frontend.app_pages.assessment import _resume_path_attempt
                        st.session_state.pop('path_practice_feedback', None)
                        _resume_path_attempt(started, replace=replace, resumed=False,
                                             navigate=st.session_state.get('assessment_page'))
            else:
                st.caption('Completed activity. No linked MCQ result is available for this historical item.')


def _render_learning_links(api, item, cache):
    topic_id = item.get('topic_id')
    if not topic_id:
        return  # Older path responses do not identify a topic safely.
    st.write('Learn this topic')
    if topic_id not in cache:
        try:
            response = api.get(f'/topics/{topic_id}/resources')
            if not isinstance(response, list):
                raise ValueError('Expected resource list')
            links = [LearningResourceRead.model_validate(row) for row in response]
            if any(link.topic_id != topic_id for link in links):
                raise ValueError('Mismatched resource topic')
            cache[topic_id] = links
        except SessionExpired:
            raise
        except ApiError as exc:
            cache[topic_id] = ('This topic is no longer available.' if exc.status_code == 404 else
                               'Learning links could not be loaded. Reload to try again; practice controls remain available.')
        except (ValidationError, ValueError, TypeError):
            cache[topic_id] = 'Learning links returned invalid data. Reload to try again; practice controls remain available.'
    links = cache[topic_id]
    if isinstance(links, str):
        st.warning(links)
    elif not links:
        st.caption('No curated learning links for this topic yet.')
    else:
        st.caption('External explanations open in a new tab. Reading is not tracked and does not complete practice.')
        for link in links:
            st.text(f'{link.title} · {link.provider}')
            st.text(link.description)
            st.link_button('Open explanation', str(link.url), key=f"learn_{item['id']}_{link.id}")

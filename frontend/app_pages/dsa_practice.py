import streamlit as st
from pydantic import TypeAdapter, ValidationError

from backend.app.schemas.external import ExternalProblemRead
from frontend.components.formatting import label
from frontend.components.layout import metric_card, page_header
from frontend.services.api_client import ApiError, SessionExpired, get_api_client


def _history(api):
    st.subheader("Recent practice history")
    st.caption("Outcomes are self-reported and unverified; they are not proof of competence.")
    if st.button("Refresh history", key="dsa_refresh_history"):
        pass  # A rerun performs reads only, never repeats a saved outcome.
    try:
        history = api.get("/dsa/practice/history")
    except SessionExpired:
        raise
    except ApiError:
        st.warning("Practice history could not be loaded. Use Refresh history to try again.")
        return
    if history:
        st.dataframe([{
            "Resource": item["resource_id"], "Outcome": label(item["outcome"]),
            "Reported time": (f"{item['solving_time_seconds']}s" if item["solving_time_seconds"] is not None else "Unavailable"),
            "Source": label(item["completion_source"]),
            "Verified": "Yes" if item["verified"] else "No",
        } for item in history], width="stretch", hide_index=True)
    else:
        st.info("No external problem attempts recorded yet.")


def render() -> None:
    api = get_api_client()
    page_header("DSA practice", "Rule-based coding recommendations from LeetCode and CodeChef.")
    st.caption("Open a problem on its official site. Opening links records nothing here; outcomes must be reported separately.")
    try:
        stats = api.get("/dsa/practice/stats")
        columns = st.columns(4)
        for column, title, value, detail in zip(columns,
                ["Solved", "Need help", "Attempted", "Average reported time"],
                [str(stats["solved"]), str(stats["need_help"]), str(stats["attempted"]),
                 f"{stats['average_solving_time_seconds']:.0f}s" if stats['average_solving_time_seconds'] is not None else "Unavailable"],
                ["Self-reported completions", "Self-reported requests for help", "Attempted outcome records", "Optional student-reported solving time"]):
            with column:
                metric_card(title, value, detail)
    except SessionExpired:
        raise
    except ApiError:
        st.warning("Practice statistics are unavailable. Your history can still be checked below.")
    _history(api)
    st.subheader("Recommended problems")
    try:
        catalog = TypeAdapter(list[ExternalProblemRead]).validate_python(api.get("/dsa/problems"))
        catalog = [problem for problem in catalog if problem.platform != 'codeforces']
    except SessionExpired:
        raise
    except (ApiError, ValidationError, TypeError):
        st.error("The coding catalog could not be loaded. Refresh the page to try again.")
        return
    if not catalog:
        st.info("The external coding catalog is empty. An administrator must load curated problems; your history remains above.")
        return
    topic_names = {p.topic_id: f"{p.subject_name} / {p.topic_name}" for p in catalog}
    topic_ids = sorted(topic_names, key=lambda key: (topic_names[key].casefold(), key))
    left, middle, right = st.columns(3)
    with left:
        if st.session_state.get('dsa_platform') == 'codeforces':
            st.session_state.dsa_platform = 'All'
            st.info('Codeforces discovery has been retired. Platform reset to All; saved history is unchanged.')
        platform = st.selectbox("Platform", ["All", "leetcode", "codechef"], key="dsa_platform")
    with middle:
        difficulty = st.selectbox("Difficulty", ["Automatic", "easy", "medium", "hard"], key="dsa_difficulty")
    with right:
        if st.session_state.get('dsa_topic') not in (None, *topic_ids):
            st.session_state.dsa_topic = None
            st.info('The previous topic is unavailable for discovery. Topic reset to All topics.')
        topic_id = st.selectbox("Topic", [None, *topic_ids],
                                format_func=lambda value: "All topics" if value is None else topic_names[value], key="dsa_topic")
    params = {"limit": 30}
    if platform != "All": params["platform"] = platform
    if difficulty != "Automatic":
        params["difficulty"] = difficulty
        st.caption(f"Explicit {difficulty} filter overrides automatic difficulty; no difficulty fallback is applied.")
    if topic_id is not None: params["topic_id"] = topic_id
    try:
        problems = TypeAdapter(list[ExternalProblemRead]).validate_python(
            api.get("/dsa/problems/recommendations", params=params))
        problems = [problem for problem in problems if problem.platform != 'codeforces']
    except SessionExpired:
        raise
    except (ApiError, ValidationError, TypeError):
        st.error("Recommendations could not be loaded. Refresh to try again; this is not an empty-result response.")
        return
    st.caption(f"{len(problems)} recommendations match your filters. Unsolved matches come before previously self-reported solved review problems.")
    if not problems:
        st.info("No coding problems match the selected filters. Change the filters; no different topic or platform was substituted.")
    for problem in problems:
        with st.container(border=True):
            st.text(f"{problem.title} - {label(problem.platform)} - {label(problem.difficulty)}")
            st.caption(f"{problem.subject_name} / {problem.topic_name}")
            st.write(problem.description or "")
            st.write(problem.recommendation_reason or "Recommendation reason unavailable.")
            if problem.difficulty_source == 'editorial':
                st.caption("Difficulty is an editorial normalized estimate, not a CodeChef rating or a cross-platform equivalence.")
            elif problem.difficulty_source == 'platform_label':
                st.caption(f"Platform difficulty: {problem.platform_difficulty}. Normalized label retains that platform label.")
            else:
                st.caption("Legacy normalized difficulty; original difficulty provenance is unavailable.")
            if problem.verification_status == 'title_only_js_required':
                st.caption("Read the full problem statement on CodeChef.")
                with st.expander("Listing details"):
                    st.caption("Page title checked; full statement not reviewed.")
            st.link_button("Open problem", str(problem.official_url), key=f"dsa_open_{problem.id}")
            with st.form(f"problem_{problem.id}_form"):
                outcome = st.selectbox("Self-reported outcome", ["attempted", "solved", "need_help", "skipped"], key=f"outcome_{problem.id}")
                seconds = st.number_input("Optional reported solving time (seconds; 0 leaves it unavailable)", min_value=0, value=0, step=30, key=f"time_{problem.id}")
                submitted = st.form_submit_button("Save outcome")
            if submitted:
                try:
                    api.post(f"/dsa/problems/{problem.id}/attempts", json={"outcome": outcome, "solving_time_seconds": seconds or None})
                except SessionExpired:
                    raise
                except ApiError:
                    st.warning("The outcome could not be confirmed and may already be saved. Refresh history before deciding whether to send again. No automatic retry was made.")
                else:
                    st.success("Saved as self-reported, unverified practice. Refresh history to see the persisted record.")

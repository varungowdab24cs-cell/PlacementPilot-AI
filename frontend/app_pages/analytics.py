import streamlit as st

from frontend.components.formatting import percentage
from frontend.components.layout import page_header
from frontend.services.api_client import get_api_client
from frontend.components.student_metrics import metric_context


def render() -> None:
    api = get_api_client()
    mastery = api.get("/adaptive/mastery")
    practice = api.get("/dsa/practice/stats")
    research = api.get("/research/student-analytics")
    page_header("My analytics", "Review the evidence behind your preparation progress.")
    columns = st.columns(4)
    values = [
        ("Estimated mastery", percentage(mastery.get("overall_score"))),
        ("Classified topics", str(mastery.get("classified_topics", 0))),
        ("DSA solved", str(practice.get("solved", 0))),
        ("Observed accuracy", percentage(mastery.get("observed_accuracy"))),
    ]
    for column, (name, value) in zip(columns, values):
        with column:
            from frontend.components.layout import metric_card

            metric_card(name, value)
    metric_context(mastery)
    st.caption("Repeated scores describe observed performance; they do not prove learning improvement.")
    st.subheader("Pre-test and post-test")
    pre_post = {
        "Pre-test": research.get("pre_test_score"),
        "Post-test": research.get("post_test_score"),
    }
    observed_pre_post = {key: value for key, value in pre_post.items() if value is not None}
    if observed_pre_post:
        st.bar_chart(observed_pre_post)
    else:
        st.info("Pre-test and post-test scores appear after experiment-tagged assessments.")

    st.subheader("Assessment accuracy and answer coverage")
    st.caption("Per-question solving time is unavailable: stored legacy values have no trustworthy measurement provenance.")
    assessments = research.get("assessment_history", [])
    if assessments:
        st.dataframe(
            [
                {
                    "Assessment": item["assessment_title"],
                    "Phase": item.get("phase") or "Unassigned",
                    "Accuracy": percentage(item["score"]),
                    "Answered / assessed": f"{item['answered_questions']} / {item['total_questions']}",
                    "Answer coverage": percentage(item["completion_rate"]),
                }
                for item in assessments
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No completed assessment history is available yet.")

    topics = mastery.get("topics", [])
    st.subheader("Topic mastery estimates")
    st.caption("Topic accuracy is the mean of completed attempt percentages for that topic, "
               "including unanswered questions; it may differ from question-weighted overall accuracy. "
               "Practice completion is the existing non-MCQ practice component, not proficiency.")
    if not topics:
        st.info("No topic evidence is available yet.")
        return
    observed_topics = {
        topic["topic_name"]: topic["mastery_score"]
        for topic in topics
        if topic["mastery_score"] is not None
    }
    if observed_topics:
        st.bar_chart(observed_topics)
    else:
        st.info("Topic scores remain unavailable until sufficient assessment evidence exists.")
    st.dataframe(
        [
            {
                "Topic": topic["topic_name"],
                "Estimated mastery": percentage(topic["mastery_score"]),
                "Mean attempt accuracy": percentage(topic["accuracy"]),
                "Consistency": percentage(topic["consistency"]),
                "Practice completion": percentage(topic["practice_completion"]),
                "Completed topic attempts": topic["assessment_count"],
            }
            for topic in topics
        ],
        width="stretch",
        hide_index=True,
    )
    timeline = research.get("topic_mastery_history", [])
    st.subheader("Mastery estimates over time")
    observed_timeline = [
        {
            "Recorded": item["recorded_at"],
            "Topic": item["topic_name"],
            "Estimated mastery": item["score"],
        }
        for item in timeline
        if item["score"] is not None
    ]
    if observed_timeline:
        st.dataframe(observed_timeline, width="stretch", hide_index=True)
    else:
        st.info("No sufficient mastery snapshots are available yet.")

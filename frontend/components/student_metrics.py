import streamlit as st


def metric_context(mastery: dict) -> None:
    st.caption(
        f"Observed accuracy: {mastery.get('correct_answers', 0)} correct / "
        f"{mastery.get('assessed_questions', 0)} assessed questions across "
        f"{mastery.get('completed_attempts', 0)} completed attempts, including unanswered questions. "
        "MCQ path practice is counted once."
    )
    st.caption(
        f"Estimated mastery scope: {mastery.get('classified_topics', 0)} classified topics / "
        f"{mastery.get('assessed_topics', 0)} assessed topics; "
        f"{mastery.get('available_topics', 0)} catalog topics have MCQs. "
        "The estimate averages only classified topics meeting the evidence threshold, "
        "using accuracy, consistency and eligible practice evidence; it is not overall accuracy "
        "or proficiency across all topics."
    )
    if mastery.get("overall_score") is None:
        st.info("Insufficient evidence to estimate mastery. Unavailable mastery is not zero performance.")
    st.caption(
        f"MCQ path activities completed: {mastery.get('completed_mcq_activities', 0)}. "
        "Completion means finishing practice, not correctness or demonstrated mastery."
    )

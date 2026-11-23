import streamlit as st
from pydantic import ValidationError

from backend.app.schemas.chat import ChatMessageRead, ChatSessionRead, TutorResponse
from frontend.services.api_client import ApiError, SessionExpired, get_api_client


PROMPTS = [
    ("Explain a concept", "Explain binary search with a simple example."),
    ("Give me a hint", "Give me a hint for solving a two-pointer problem."),
    ("Practice aptitude", "Help me solve a percentage aptitude question."),
]
# These exact responses are returned only after the chat route rolls back.
ROLLED_BACK = {
    (503, "AI tutoring is not configured"): "AI tutoring is not configured. Ask the maintainer to enable it.",
    (503, "The AI tutoring provider is unavailable"): "The AI tutoring provider is unavailable. Try again later.",
    (502, "The AI provider returned an invalid response"): "The AI provider returned an invalid response. Try again later.",
    (429, "AI request rate limit exceeded"): "Too many tutoring requests. Wait before trying again.",
}


def _remember_draft():
    st.session_state.tutor_drafts[st.session_state.tutor_active] = st.session_state.tutor_draft


def _activate():
    _remember_draft()
    active = st.session_state.tutor_conversation
    st.session_state.tutor_active = active
    st.session_state.tutor_draft = st.session_state.tutor_drafts.get(active, "")


def _new_conversation():
    st.session_state.tutor_conversation = None
    _activate()


def _send(api, active, text, messages):
    drafts = st.session_state.tutor_drafts
    issues = st.session_state.tutor_issues
    drafts[active] = text
    pending = {"kind": "uncertain", "text": text, "baseline": [m.id for m in messages]}
    # Set before any write: a stopped rerun must not silently repeat the request.
    issues[active] = pending
    try:
        with st.spinner("Sending your message…"):
            if active is None:
                session = ChatSessionRead.model_validate(
                    api.post("/chat/sessions", json={"title": "Placement tutoring"})
                )
                active = session.id
                drafts[active] = text
                drafts[None] = ""
                issues.pop(None, None)
                issues[active] = pending
                st.session_state.tutor_next_conversation = active
            response = TutorResponse.model_validate(api.post(
                f"/chat/sessions/{active}/messages",
                json={"message": text, "mode": st.session_state.tutor_mode},
            ))
            if response.session_id != active or not response.answer.strip():
                raise ValueError("Unconfirmed chat response")
    except SessionExpired:
        raise
    except ApiError as error:
        known = ROLLED_BACK.get((error.status_code, error.detail))
        if error.status_code in (403, 404, 422):
            known = "This message was rejected. Refresh conversations and check your message before sending again."
        if known:
            issues[active] = {"kind": "error", "message": known + " Your draft is kept; no message was saved."}
        # Other errors, including network errors and unreadable responses, keep
        # the uncertainty marker. Never automatically repeat a non-idempotent POST.
    except (ValidationError, ValueError, TypeError):
        pass  # A malformed success can follow a committed message.
    else:
        drafts[active] = ""
        issues.pop(active, None)
        st.session_state.tutor_next_conversation = active
    st.rerun()


def render() -> None:
    token = st.session_state.get("access_token")
    if st.session_state.get("tutor_owner") != token:
        for key in list(st.session_state):
            if key.startswith("tutor_") or key == "chat_session_id":
                del st.session_state[key]
        st.session_state.tutor_owner = token
    if not token:
        st.info("Sign in to use your AI tutor.")
        return
    st.session_state.setdefault("tutor_drafts", {})
    st.session_state.setdefault("tutor_issues", {})
    st.session_state.setdefault("tutor_active", None)
    st.session_state.setdefault("tutor_conversation", None)
    st.session_state.setdefault("tutor_draft", "")
    st.session_state.setdefault("tutor_mode", "concept")
    if "tutor_next_conversation" in st.session_state:
        active = st.session_state.pop("tutor_next_conversation")
        st.session_state.tutor_conversation = active
        st.session_state.tutor_active = active
        st.session_state.tutor_draft = st.session_state.tutor_drafts.get(active, "")

    api = get_api_client()
    st.subheader("AI tutor")
    st.caption("Ask for an explanation or hint. Tutoring guidance does not change your official scores.")
    sessions = []
    loaded = True
    try:
        sessions = [ChatSessionRead.model_validate(s) for s in api.get("/chat/sessions")]
    except SessionExpired:
        raise
    except (ApiError, ValidationError, TypeError):
        loaded = False
        st.error("Conversations could not be loaded. Your draft is kept. Use Refresh history to reconnect.")
    choices = {s.id: s for s in sessions}
    active = st.session_state.tutor_active
    if loaded and active is not None and active not in choices:
        st.warning("The selected conversation is no longer available. Start a new conversation or choose another.")
        loaded = False  # Never silently attach an old draft to another conversation.
    options = [None, *choices]
    if active is not None and active not in choices:
        options.append(active)
    with st.container(border=True):
        left, right = st.columns([3, 1], vertical_alignment="bottom")
        with left:
            st.selectbox("Conversation history", options, key="tutor_conversation", on_change=_activate,
                         format_func=lambda value: "New conversation draft" if value is None else
                         f"{choices[value].title or 'Conversation'} · #{value}" if value in choices else "Unavailable conversation",
                         persist_state="session")
        with right:
            st.button("New conversation", on_click=_new_conversation, width="stretch")
        # Each rerun reads owned history. Refresh is read-only, never a resend.
        st.button("Refresh history", width="content")

    messages = []
    history_loaded = loaded
    if active is not None and loaded:
        try:
            messages = [ChatMessageRead.model_validate(m) for m in api.get(f"/chat/sessions/{active}/messages")]
            if any(m.session_id != active for m in messages):
                raise ValueError("Mismatched conversation history")
        except SessionExpired:
            raise
        except (ApiError, ValidationError, TypeError, ValueError):
            history_loaded = False
            st.error("Message history could not be loaded. Your draft is kept. Use Refresh history before sending.")
    issue = st.session_state.tutor_issues.get(active)
    if issue and issue["kind"] == "uncertain" and history_loaded:
        fresh = [m for m in messages if m.id not in issue["baseline"]]
        # Reconcile only a complete user/assistant pair after the known baseline.
        matched = [i for i, m in enumerate(fresh) if m.role == "user" and m.content == issue["text"]]
        if len(matched) == 1 and matched[0] + 1 < len(fresh) and fresh[matched[0] + 1].role == "assistant":
            st.session_state.tutor_issues.pop(active)
            if st.session_state.tutor_draft == issue["text"]:
                st.session_state.tutor_draft = ""
                st.session_state.tutor_drafts[active] = ""
            issue = None
            st.success("Your saved reply was found in conversation history.")
    if issue:
        if issue["kind"] == "uncertain":
            st.warning("Delivery is uncertain. Your draft is kept. Refresh history to check for a saved reply. "
                       "Sending again could duplicate the message, so send is paused for this conversation. "
                       "If no reply appears, wait and refresh again; no request is retried automatically.")
        else:
            st.error(issue["message"])
    uncertain = bool(issue and issue["kind"] == "uncertain")
    if not messages:
        st.info("Write a message below. A conversation is created only when you send your first message.")
    else:
        with st.container(height=300, border=True):
            for message in messages:
                with st.chat_message(message.role):
                    st.markdown(message.content, unsafe_allow_html=False)
    st.selectbox("Tutor mode", ["concept", "hint", "aptitude", "programming"], key="tutor_mode",
                 disabled=uncertain, persist_state="session")
    st.caption("Suggested prompts fill your draft; choose Send message when ready.")
    columns = st.columns(3)
    for column, (caption, prompt) in zip(columns, PROMPTS):
        if column.button(caption, disabled=uncertain, width="stretch"):
            st.session_state.tutor_draft = prompt
            st.session_state.tutor_drafts[active] = prompt
    draft = st.text_area("Your message", key="tutor_draft", height=120, max_chars=8000,
                         on_change=_remember_draft, disabled=uncertain, persist_state="session")
    if st.button("Send message", type="primary", disabled=not history_loaded or uncertain or not draft.strip()):
        _send(api, active, draft, messages)

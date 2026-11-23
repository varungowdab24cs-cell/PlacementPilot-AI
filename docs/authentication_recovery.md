# Protected-page reload and sign-in recovery

All eight internal protected routes remain registered before authentication.
Their gated renderers show sign-in without fetching protected backend data.
Renderer modules live in `frontend/app_pages`, avoiding the legacy Streamlit
`pages` autodiscovery mechanism that can reject callable deep links before
`st.navigation` registers them. Startup remains `streamlit run frontend/app.py`.

Only allowlisted internal page IDs can be retained as a destination. Invalid
credentials preserve that destination and show an invalid-email/password error.
Successful sign-in clears prior student/widget state, installs the returned JWT
in session memory, and uses internal navigation to return to the requested page.
Without a retained destination the landing page is Dashboard. External URLs,
path traversal and unknown IDs cannot become redirects. Unknown URL routes keep
Streamlit's native missing-page handling, distinct from registered protected
routes.

A protected API 401 clears credentials and all student session state, retains
only a sanitized destination and sign-in explanation, then reruns through the
gate. Explicit logout clears all state, including pending destinations, and
routes to Sign in. Both sidebar and Settings logout use the same transition.
Signing in as another student cannot restore the previous student's answers,
results or retained submissions. Valid-session assessment recovery is unchanged.

Authentication does not survive a browser-session reload. No cookies,
localStorage, refresh tokens or persistent token storage are introduced. Unsaved
answers and retained submission payloads are lost when session memory is lost;
completed server-side activity remains accessible after sign-in. This repair
does not add persistence or recovery for unsaved work.

Verification used a new `placementpilot-auth-rehearsal-20261118.db` with synthetic
students. Browser checks covered an unauthenticated deep link, invalid login,
intended-page return, a real assessment submission, learning-path reload,
reauthentication with persisted path, explicit logout, and a second student's
clean dashboard/path. API-expiry state transitions and all known route gates
are additionally covered by isolated AppTests. No production/demo/previous
rehearsal database was used for this verification.

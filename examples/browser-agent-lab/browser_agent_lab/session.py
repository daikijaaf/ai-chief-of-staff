"""Session reuse on the practice site (requirement B5, from C14).

The Aside pattern: the agent works inside the owner's existing login
session instead of treating every run as a fresh, logged-out browser.
Here that is demonstrated on the bundled practice site only:

- The practice site has a login page (`site/login.html`) and a members
  page (`site/member.html`). A successful login sets a session cookie;
  the members page shows its content only when that cookie is present.
- The only credentials are the practice site's own dummy values below.
  They are printed on the login page itself and work nowhere else. No
  real account is involved.
- When the agent runs with a persistent browser profile
  (Playwright `launch_persistent_context`, `RunConfig.profile_dir`),
  the session cookie is stored in the profile. A later run with the
  same profile finds the session already present and reaches the
  members page without logging in again.

Logging in is an explicit opt-in (`RunConfig.auto_login`, CLI
`--login`): it is performed by this module, with the configured
credentials, before the goal loop starts. It is not a planner-chosen
action, so it does not pass through the planner's safety gates; the
gates continue to apply to every action the planner proposes,
including on the login page itself.
"""
from __future__ import annotations

# Dummy credentials for the practice site only. They are also printed
# on the login page; they are not used anywhere else.
DEFAULT_USERNAME = "demo"
DEFAULT_PASSWORD = "demo-pass"

LOGIN_PATH = "/login.html"
MEMBER_PATH = "/member.html"
# Visible only when the session cookie is present (see site/member.html).
LOGGED_IN_MARKER = "Members area"


class SessionError(RuntimeError):
    """Raised when a login attempt does not produce a session."""


def is_logged_in(page) -> bool:
    text = page.evaluate("() => document.body ? document.body.innerText : ''")
    return LOGGED_IN_MARKER in text


def ensure_session(page, base_url: str, username: str = DEFAULT_USERNAME,
                   password: str = DEFAULT_PASSWORD) -> str:
    """Make sure the browser holds a login session for the practice site.

    Returns "existing_session" when the profile already carried a
    session (no login was performed) and "logged_in" when this call
    filled in the login form. Raises SessionError when the login does
    not produce a session.
    """
    page.goto(base_url + MEMBER_PATH, timeout=10_000)
    page.wait_for_load_state("load", timeout=10_000)
    if is_logged_in(page):
        return "existing_session"

    page.goto(base_url + LOGIN_PATH, timeout=10_000)
    page.wait_for_load_state("load", timeout=10_000)
    page.fill("input[name='username']", username)
    page.fill("input[name='password']", password)
    page.click("button[type='submit']")
    page.wait_for_load_state("load", timeout=10_000)
    if page.url.rstrip("/").endswith(LOGIN_PATH):
        # The login page rejected the credentials and stayed put.
        raise SessionError(
            "login failed: the practice site did not accept the credentials")
    if not is_logged_in(page):
        page.goto(base_url + MEMBER_PATH, timeout=10_000)
        page.wait_for_load_state("load", timeout=10_000)
    if not is_logged_in(page):
        raise SessionError("login failed: no session after submitting the form")
    return "logged_in"

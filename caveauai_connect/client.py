"""The one place that talks to caveauAI.

Rules this file keeps (tests/caveauai_connect_app_test.php pins them):
- the key is read from caveauAI Settings per call (Password field), sent only as the X-MCP-Token header,
  never logged, never put in a URL, never returned;
- https only, and redirects are not followed (a redirect would carry the header to another host);
- every failure becomes a fixed sentence: no exception text, no server text. Frappe Flow hands a tool's
  exception text straight to the model, so nothing here raises;
- refusals from caveauAI are mapped by code and reason to this file's own sentences, never passed through.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import frappe
import requests

SETTINGS = "caveauAI Settings"

PATH_SEARCH = "/api/mcp/search"
PATH_COMPLIANCE = "/api/mcp/compliance_check"
PATH_PROPOSE = "/api/mcp/loops/propose"
# 2026-12-20: a regulation's name -> its caveauAI document_id (the only GET this app makes).
PATH_REGULATIONS = "/api/mcp/obligations/regulations"

# Search was 30 s until 2026-12-20, when searches of 32-37 s (all answered) came back to the chat as "could not be
# reached". It runs as a background job since then, so a longer wait holds no web worker.
TIMEOUTS = {PATH_SEARCH: 90, PATH_COMPLIANCE: 180, PATH_PROPOSE: 120, PATH_REGULATIONS: 30}
GET_PATHS = {PATH_REGULATIONS}

UNREACHABLE = "caveauAI could not be reached. Try again later."
FAILED = "caveauAI could not answer this request. Try again later."

BY_STATUS = {
    401: "caveauAI did not accept the key in caveauAI Settings. An administrator needs to replace it.",
    403: "The caveauAI key in caveauAI Settings is not allowed to do this.",
    404: "caveauAI does not know this request. The caveauAI address or the regulation may be wrong.",
    429: "caveauAI is limiting requests from this key right now. Try again later.",
}

# caveauAI Loops refusals (platform/includes/erp_loops_propose.php codes), in this app's own words.
BY_CODE = {
    "invalid_request": "caveauAI could not read the invoice name.",
    "loops_off": "caveauAI Loops is switched off for this workspace.",
    "loops_not_connected": "caveauAI Loops is not connected to this ERPNext site yet.",
    "loops_rate_limited": "Too many reminder proposals from this key this hour. Try again later.",
}
NOT_PROPOSED = {
    "not_open": "This invoice is not a submitted invoice with an amount outstanding.",
    "no_due_date": "This invoice has no due date, so it cannot be overdue.",
    "within_grace": "This invoice is not far enough past its due date yet.",
    "below_min_amount": "The amount outstanding is below the minimum for reminders.",
    "excluded_group": "The customer's group is excluded from reminders.",
    "max_reminders": "This invoice already had the most reminders allowed.",
    "cadence": "A reminder was proposed for this invoice recently; caveauAI waits longer between reminders.",
    "already_proposed": "A proposal for this invoice was just created.",
    "not_submitted": "This invoice is not submitted.",
    "not_outstanding": "This invoice has nothing outstanding.",
}


def parse_roles(text: str | None) -> list[str]:
    """One role per line, trimmed, de-duplicated, order kept."""
    out: list[str] = []
    for line in (text or "").splitlines():
        role = line.strip()
        if role and role not in out:
            out.append(role)
    return out


def base_url_problem(url: str) -> str | None:
    """None when url is a bare https origin, else why not."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return "The caveauAI address is not a valid URL."
    if parts.scheme != "https":
        return "The caveauAI address must start with https://."
    if not parts.hostname or parts.username or parts.password:
        return "The caveauAI address must be a host name without a user name or password."
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        return "The caveauAI address must not have a path, query or fragment."
    return None


# A caveauAI key is "mcp_" and 48 hex characters. 2026-12-22 (Loops step 5.4 proof): the browser filled the site's
# saved login password into this Password field, so the app sent that password to caveauAI instead of the key.
KEY_SHAPE = re.compile(r"mcp_[0-9a-f]{48}")
NOT_A_KEY = (
    "This is not a caveauAI key: caveauAI keys start with mcp_ and are 52 characters long. If your browser filled in"
    " a saved password here, clear the field and paste the key you created on caveauAI's Loops page."
)


def key_problem(value: str | None) -> str | None:
    """None when value is empty, unchanged (Frappe shows a stored password as asterisks) or shaped like a key."""
    v = (value or "").strip()
    if not v or set(v) == {"*"} or KEY_SHAPE.fullmatch(v):
        return None
    return NOT_A_KEY


def denied(user: str) -> str | None:
    """None when caveauAI is enabled and user holds an allowed role, else the sentence to show."""
    settings = frappe.get_cached_doc(SETTINGS)
    if not settings.enabled:
        return "caveauAI is switched off in caveauAI Settings."
    allowed = set(parse_roles(settings.allowed_roles))
    if not allowed or not allowed.intersection(frappe.get_roles(user)):
        return "Your role may not use caveauAI from ERPNext. Ask an administrator to add it in caveauAI Settings."
    return None


def post(path: str, body: dict) -> dict:
    """POST body to caveauAI. Returns the response dict, or {"error": <fixed sentence>, ...}."""
    if path not in TIMEOUTS or path in GET_PATHS:
        return {"error": FAILED}
    return _call("POST", path, body)


def get(path: str, params: dict) -> dict:
    """GET path?params from caveauAI (no key in the query string: the key goes only in the header)."""
    if path not in GET_PATHS:
        return {"error": FAILED}
    return _call("GET", path, params)


def _call(method: str, path: str, payload: dict) -> dict:
    settings = frappe.get_cached_doc(SETTINGS)
    base = (settings.base_url or "").strip().rstrip("/")
    if not base or base_url_problem(base):
        return {"error": "caveauAI Settings has no valid caveauAI address."}
    token = settings.get_password("token", raise_exception=False) or ""
    if not token:
        return {"error": "caveauAI Settings has no caveauAI key."}
    try:
        response = requests.request(
            method,
            base + path,
            **({"params": payload} if method == "GET" else {"json": payload}),
            headers={"X-MCP-Token": token, "Accept": "application/json"},
            timeout=TIMEOUTS[path],
            allow_redirects=False,
        )
    except Exception:
        return {"error": UNREACHABLE}
    finally:
        token = ""
    try:
        data = response.json()
    except Exception:
        data = None
    status = int(getattr(response, "status_code", 0) or 0)
    if 200 <= status < 300:
        return data if isinstance(data, dict) else {"error": FAILED}
    code = data.get("code") if isinstance(data, dict) else None
    if code == "not_proposed":
        reason = data.get("reason") if isinstance(data, dict) else None
        return {"error": NOT_PROPOSED.get(reason, "caveauAI cannot propose a reminder for this invoice."),
                "code": code, "reason": reason if reason in NOT_PROPOSED else None}
    if code in BY_CODE:
        return {"error": BY_CODE[code], "code": code}
    return {"error": BY_STATUS.get(status, FAILED), "status": status}


def app_url(path: str) -> str | None:
    """caveauAI address + a path caveauAI returned (only a plain absolute path is accepted)."""
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or any(
        c in path for c in "?#\\ \t\r\n"
    ):
        return None
    base = (frappe.get_cached_doc(SETTINGS).base_url or "").strip().rstrip("/")
    return None if base_url_problem(base) else base + path

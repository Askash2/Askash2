"""Client for LeetCode's (undocumented) GraphQL endpoint.

The endpoint is not an official public API, so every response is validated
before being handed to the rest of the application. Any problem is raised as
``LeetCodeAPIError`` (or a subclass) so the caller can keep the last good card.
"""

from __future__ import annotations

import base64
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

GRAPHQL_URL = "https://leetcode.com/graphql"

HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com/",
    "User-Agent": "Mozilla/5.0",
}

DEFAULT_TIMEOUT = 20  # seconds
MAX_ATTEMPTS = 4
RETRY_STATUS = {429, 500, 502, 503, 504}

PROFILE_QUERY = """
query userProfileCard($username: String!) {
  allQuestionsCount {
    difficulty
    count
  }
  matchedUser(username: $username) {
    username
    profile {
      ranking
    }
    badges {
      name
      displayName
      icon
    }
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
    userCalendar {
      streak
      totalActiveDays
      submissionCalendar
    }
    %(year_calendars)s
  }
  userContestRanking(username: $username) {
    attendedContestsCount
    badge {
      name
    }
    rating
    globalRanking
    totalParticipants
    topPercentage
  }
  userContestRankingHistory(username: $username) {
    attended
    rating
    ranking
    contest {
      title
      startTime
    }
  }
}
"""


class LeetCodeAPIError(RuntimeError):
    """Raised when data cannot be fetched or has an unexpected shape."""


class UserNotFoundError(LeetCodeAPIError):
    """Raised when the requested LeetCode profile does not exist."""


def _calendar_years(today: date, weeks: int) -> list[int]:
    """Calendar years overlapping the heatmap window (plus a week of margin).

    LeetCode's default ``userCalendar`` returns a rolling year, but that is not
    documented, so the explicit per-year calendars are fetched as well and merged.
    """
    start = today - timedelta(weeks=weeks, days=7)
    return list(range(start.year, today.year + 1))


def build_query(years: list[int]) -> str:
    year_calendars = "\n    ".join(
        f"cal{y}: userCalendar(year: {int(y)}) {{ submissionCalendar }}" for y in years
    )
    return PROFILE_QUERY % {"year_calendars": year_calendars}


def _auth_cookies() -> dict[str, str]:
    """Optional credentials from the environment. Never hardcoded or committed."""
    cookies = {}
    session = os.environ.get("LEETCODE_SESSION")
    csrf = os.environ.get("LEETCODE_CSRF_TOKEN")
    if session:
        cookies["LEETCODE_SESSION"] = session
    if csrf:
        cookies["csrftoken"] = csrf
    return cookies


def _post(payload: dict, timeout: float, session: requests.Session) -> dict:
    headers = dict(HEADERS)
    cookies = _auth_cookies()
    if "csrftoken" in cookies:
        headers["x-csrftoken"] = cookies["csrftoken"]

    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = session.post(
                GRAPHQL_URL, json=payload, headers=headers, cookies=cookies, timeout=timeout
            )
        except requests.Timeout as exc:
            last_error = LeetCodeAPIError(f"request timed out after {timeout}s")
            last_error.__cause__ = exc
        except requests.RequestException as exc:
            last_error = LeetCodeAPIError(f"network error: {exc}")
        else:
            if resp.status_code in RETRY_STATUS:
                kind = "rate limited" if resp.status_code == 429 else "server error"
                last_error = LeetCodeAPIError(f"HTTP {resp.status_code} ({kind})")
                retry_after = resp.headers.get("Retry-After", "")
                if retry_after.isdigit() and attempt < MAX_ATTEMPTS:
                    time.sleep(min(int(retry_after), 60))
                    continue
            elif resp.status_code != 200:
                raise LeetCodeAPIError(
                    f"HTTP {resp.status_code} from LeetCode: {resp.text[:200]!r}"
                )
            else:
                try:
                    body = resp.json()
                except ValueError as exc:
                    raise LeetCodeAPIError(
                        f"invalid JSON in response: {resp.text[:200]!r}"
                    ) from exc
                if not isinstance(body, dict):
                    raise LeetCodeAPIError("response JSON is not an object")
                return body

        if attempt < MAX_ATTEMPTS:
            time.sleep(2 ** attempt)
    assert last_error is not None
    raise LeetCodeAPIError(f"giving up after {MAX_ATTEMPTS} attempts: {last_error}")


def _parse_calendar(raw: Any, label: str) -> dict[int, int]:
    """Decode LeetCode's JSON-encoded ``submissionCalendar`` string."""
    if raw in (None, ""):
        return {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError as exc:
            raise LeetCodeAPIError(f"{label}: submissionCalendar is not valid JSON") from exc
    if not isinstance(raw, dict):
        raise LeetCodeAPIError(f"{label}: submissionCalendar is not an object")
    result: dict[int, int] = {}
    for ts, count in raw.items():
        try:
            result[int(ts)] = int(count)
        except (TypeError, ValueError) as exc:
            raise LeetCodeAPIError(f"{label}: bad calendar entry {ts!r}: {count!r}") from exc
    return result


def _require(obj: Any, key: str, kind: type, where: str) -> Any:
    if not isinstance(obj, dict) or key not in obj or not isinstance(obj[key], kind):
        raise LeetCodeAPIError(f"unexpected response structure: missing {where}.{key}")
    return obj[key]


def normalize_response(body: dict, years: list[int]) -> dict:
    """Validate a raw GraphQL response and turn it into plain Python data."""
    data = body.get("data")
    errors = body.get("errors") or []
    user = data.get("matchedUser") if isinstance(data, dict) else None

    if user is None:
        messages = "; ".join(str(e.get("message", e)) for e in errors if isinstance(e, dict))
        if "does not exist" in messages.lower():
            raise UserNotFoundError(messages)
        raise LeetCodeAPIError(f"GraphQL error: {messages or 'no matchedUser in response'}")
    if errors:
        # Partial data: anything but a missing contest ranking is treated as fatal.
        messages = "; ".join(str(e.get("message", e)) for e in errors if isinstance(e, dict))
        paths = {tuple(e.get("path") or ()) for e in errors if isinstance(e, dict)}
        if not all(p and p[0] in ("userContestRanking", "userContestRankingHistory") for p in paths):
            raise LeetCodeAPIError(f"GraphQL error: {messages}")

    username = _require(user, "username", str, "matchedUser")
    profile = _require(user, "profile", dict, "matchedUser")
    ranking = profile.get("ranking")
    stats = _require(user, "submitStatsGlobal", dict, "matchedUser")
    ac = _require(stats, "acSubmissionNum", list, "submitStatsGlobal")
    all_counts = _require(data, "allQuestionsCount", list, "data")

    solved = {str(i.get("difficulty")): int(i.get("count") or 0) for i in ac if isinstance(i, dict)}
    totals = {str(i.get("difficulty")): int(i.get("count") or 0) for i in all_counts if isinstance(i, dict)}
    for diff in ("Easy", "Medium", "Hard"):
        if diff not in solved or diff not in totals:
            raise LeetCodeAPIError(f"unexpected response structure: no {diff} statistics")

    calendar_obj = user.get("userCalendar")
    if not isinstance(calendar_obj, dict):
        raise LeetCodeAPIError("unexpected response structure: missing matchedUser.userCalendar")
    submissions = _parse_calendar(calendar_obj.get("submissionCalendar"), "userCalendar")
    for y in years:
        year_obj = user.get(f"cal{y}")
        if isinstance(year_obj, dict):
            for ts, count in _parse_calendar(year_obj.get("submissionCalendar"), f"cal{y}").items():
                submissions[ts] = max(count, submissions.get(ts, 0))

    contest = data.get("userContestRanking")
    history_raw = data.get("userContestRankingHistory") or []
    if not isinstance(history_raw, list):
        raise LeetCodeAPIError("unexpected response structure: contest history is not a list")
    history = []
    for item in history_raw:
        if not isinstance(item, dict):
            continue
        c = item.get("contest") or {}
        history.append(
            {
                "attended": bool(item.get("attended")),
                "rating": item.get("rating"),
                "ranking": item.get("ranking"),
                "title": c.get("title"),
                "start_time": c.get("startTime"),
            }
        )

    return {
        "username": username,
        "ranking": ranking if isinstance(ranking, int) else None,
        "solved": solved,
        "question_totals": totals,
        "contest": (
            {
                "rating": contest.get("rating"),
                "global_ranking": contest.get("globalRanking"),
                "total_participants": contest.get("totalParticipants"),
                "top_percentage": contest.get("topPercentage"),
                "attended_count": contest.get("attendedContestsCount"),
                "badge": _contest_badge(contest, user),
            }
            if isinstance(contest, dict)
            else None
        ),
        "contest_history": history,
        "calendar": {
            "submissions": submissions,
            "streak": calendar_obj.get("streak"),
            "total_active_days": calendar_obj.get("totalActiveDays"),
        },
    }


def _contest_badge(contest: dict, user: dict) -> dict | None:
    """Current contest badge (Knight / Guardian) with its icon URL, if any."""
    badge = contest.get("badge")
    name = badge.get("name") if isinstance(badge, dict) else None
    if not name:
        return None
    icon = None
    for b in user.get("badges") or []:
        if isinstance(b, dict) and b.get("name") == name and b.get("icon"):
            icon = b["icon"]
            break
    if icon and icon.startswith("/"):
        icon = "https://leetcode.com" + icon
    return {"name": str(name), "icon_url": icon}


def fetch_icon_data_uri(url: str, timeout: float = DEFAULT_TIMEOUT) -> str | None:
    """Download a badge icon and return it as a data URI.

    GitHub serves README images through a proxy that does not load external
    resources referenced inside an SVG, so the icon must be embedded. Failure is
    not fatal: the card falls back to a text-only badge.
    """
    if not url.startswith("https://"):
        return None
    try:
        resp = requests.get(url, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=timeout)
    except requests.RequestException:
        return None
    ctype = resp.headers.get("Content-Type", "").split(";")[0].strip()
    if resp.status_code != 200 or ctype not in ("image/png", "image/svg+xml", "image/webp") \
            or len(resp.content) > 512 * 1024:
        return None
    return f"data:{ctype};base64," + base64.b64encode(resp.content).decode("ascii")


def fetch_profile(
    username: str,
    weeks: int = 52,
    today: date | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    session: requests.Session | None = None,
) -> dict:
    """Fetch everything needed for the card in a single GraphQL request."""
    today = today or datetime.now(timezone.utc).date()
    years = _calendar_years(today, weeks)
    payload = {"query": build_query(years), "variables": {"username": username}}
    session = session or requests.Session()
    raw = normalize_response(_post(payload, timeout, session), years)
    badge = (raw.get("contest") or {}).get("badge")
    if badge and badge.get("icon_url"):
        badge["icon"] = fetch_icon_data_uri(badge["icon_url"], timeout)
    return raw

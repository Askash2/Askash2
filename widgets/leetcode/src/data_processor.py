"""Turn normalized API data into structures ready for rendering."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

DIFFICULTIES = ("Easy", "Medium", "Hard")

HEATMAP_COLORS = ("#161B22", "#0E4429", "#006D32", "#26A641", "#39D353")


def get_activity_color(count: int) -> str:
    if count <= 0:
        return HEATMAP_COLORS[0]
    if count <= 2:
        return HEATMAP_COLORS[1]
    if count <= 5:
        return HEATMAP_COLORS[2]
    if count <= 9:
        return HEATMAP_COLORS[3]
    return HEATMAP_COLORS[4]


def process_solved_stats(data: dict) -> dict:
    """``data`` holds ``solved`` and ``question_totals`` keyed by difficulty."""
    solved = data.get("solved") or {}
    totals = data.get("question_totals") or {}
    result: dict = {}
    for diff in DIFFICULTIES:
        s = max(int(solved.get(diff) or 0), 0)
        t = max(int(totals.get(diff) or 0), 0)
        progress = min(max(s / t, 0.0), 1.0) if t else 0.0
        result[diff.lower()] = {"solved": s, "total": t, "progress": progress}
    result["total_solved"] = sum(result[d.lower()]["solved"] for d in DIFFICULTIES)
    result["total_questions"] = sum(result[d.lower()]["total"] for d in DIFFICULTIES)
    return result


def process_contest_history(history: list) -> list[dict]:
    """Attended contests with a rating, sorted chronologically."""
    out = []
    for item in history or []:
        if not item.get("attended"):
            continue
        rating, ts = item.get("rating"), item.get("start_time")
        if rating is None or ts is None:
            continue
        try:
            out.append(
                {
                    "timestamp": int(ts),
                    "rating": float(rating),
                    "ranking": item.get("ranking"),
                    "contest": item.get("title") or "",
                }
            )
        except (TypeError, ValueError):
            continue
    out.sort(key=lambda e: e["timestamp"])
    return out


def calculate_highest_rating(history: list[dict]) -> float | None:
    return max((e["rating"] for e in history), default=None)


def ts_to_date(ts: int) -> date:
    """LeetCode calendar keys are UTC midnights; always convert in UTC."""
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).date()


def process_activity_calendar(
    calendar: dict, today: date | None = None, weeks: int = 52
) -> dict:
    """Build a ``weeks`` x 7 grid (Sunday-first) ending with the week of ``today``.

    Days after ``today`` in the final week are omitted. Missing days count as 0.
    """
    today = today or datetime.now(timezone.utc).date()
    per_day: dict[date, int] = {}
    for ts, count in (calendar.get("submissions") or {}).items():
        d = ts_to_date(ts)
        per_day[d] = per_day.get(d, 0) + int(count)

    days_since_sunday = (today.weekday() + 1) % 7
    start = today - timedelta(days=days_since_sunday + 7 * (weeks - 1))

    columns = []
    total = active = 0
    for w in range(weeks):
        col = []
        for r in range(7):
            d = start + timedelta(days=7 * w + r)
            if d > today:
                break
            c = per_day.get(d, 0)
            total += c
            active += c > 0
            col.append({"date": d, "count": c, "color": get_activity_color(c)})
        columns.append(col)

    return {
        "start": start,
        "end": today,
        "weeks": columns,
        "total_submissions": total,
        "active_days": active,
        "streak": calendar.get("streak"),
    }


def build_card_data(raw: dict, today: date | None = None, weeks: int = 52) -> dict:
    history = process_contest_history(raw.get("contest_history") or [])
    contest = raw.get("contest") or {}
    rating = contest.get("rating")
    if rating is None and history:
        rating = history[-1]["rating"]
    highest = calculate_highest_rating(history)
    if highest is None:
        highest = rating
    return {
        "username": raw.get("username") or "",
        "ranking": raw.get("ranking"),
        "solved": process_solved_stats(raw),
        "contest": {
            "rating": rating,
            "highest": highest,
            "global_ranking": contest.get("global_ranking"),
            "top_percentage": contest.get("top_percentage"),
            "attended": contest.get("attended_count") or len(history),
            "badge": contest.get("badge"),
            "history": history,
        },
        "activity": process_activity_calendar(raw.get("calendar") or {}, today, weeks),
    }

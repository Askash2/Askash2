import json
import unittest
from datetime import date, datetime, timezone
from unittest import mock

from src import leetcode_api
from src.data_processor import (
    build_card_data,
    calculate_highest_rating,
    get_activity_color,
    process_activity_calendar,
    process_contest_history,
    process_solved_stats,
    ts_to_date,
)


def utc_ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def mock_response(calendar=None, history=None, contest=True, errors=None, user=True):
    cal = json.dumps(calendar or {})
    data = {
        "allQuestionsCount": [
            {"difficulty": "All", "count": 4129},
            {"difficulty": "Easy", "count": 978},
            {"difficulty": "Medium", "count": 2155},
            {"difficulty": "Hard", "count": 996},
        ],
        "matchedUser": {
            "username": "askashh",
            "profile": {"ranking": 35775},
            "submitStatsGlobal": {"acSubmissionNum": [
                {"difficulty": "All", "count": 1007},
                {"difficulty": "Easy", "count": 285},
                {"difficulty": "Medium", "count": 534},
                {"difficulty": "Hard", "count": 188},
            ]},
            "userCalendar": {"streak": 3, "totalActiveDays": 3, "submissionCalendar": cal},
        } if user else None,
        "userContestRanking": {
            "attendedContestsCount": 2, "rating": 1750.4, "globalRanking": 100,
            "totalParticipants": 1000, "topPercentage": 10.0,
        } if contest else None,
        "userContestRankingHistory": history or [],
    }
    body = {"data": data}
    if errors:
        body["errors"] = errors
    return body


HISTORY = [
    {"attended": True, "rating": 1750, "ranking": 800, "contest": {"title": "Biweekly 2", "startTime": 1761000000}},
    {"attended": False, "rating": 1500, "ranking": 0, "contest": {"title": "Skipped", "startTime": 1760500000}},
    {"attended": True, "rating": 1600, "ranking": 1200, "contest": {"title": "Weekly 1", "startTime": 1760000000}},
    {"attended": True, "rating": None, "ranking": 5, "contest": {"title": "Broken", "startTime": 1762000000}},
]


class NormalizeTests(unittest.TestCase):
    def test_full_response(self):
        raw = leetcode_api.normalize_response(mock_response(history=HISTORY), [2025])
        self.assertEqual(raw["username"], "askashh")
        self.assertEqual(raw["ranking"], 35775)
        self.assertEqual(raw["solved"]["Medium"], 534)

    def test_contest_badge(self):
        body = mock_response()
        body["data"]["userContestRanking"]["badge"] = {"name": "Knight"}
        body["data"]["matchedUser"]["badges"] = [
            {"name": "Submission Badge", "icon": "https://x/lg365.png"},
            {"name": "Knight", "icon": "/static/images/badges/knight.png"},
        ]
        raw = leetcode_api.normalize_response(body, [])
        self.assertEqual(raw["contest"]["badge"],
                         {"name": "Knight", "icon_url": "https://leetcode.com/static/images/badges/knight.png"})
        self.assertIsNone(leetcode_api.normalize_response(mock_response(), [])["contest"]["badge"])

    def test_missing_user(self):
        body = mock_response(user=False, errors=[{"message": "That user does not exist."}])
        with self.assertRaises(leetcode_api.UserNotFoundError):
            leetcode_api.normalize_response(body, [])

    def test_unexpected_structure(self):
        body = mock_response()
        del body["data"]["matchedUser"]["submitStatsGlobal"]
        with self.assertRaises(leetcode_api.LeetCodeAPIError):
            leetcode_api.normalize_response(body, [])

    def test_invalid_calendar_json(self):
        body = mock_response()
        body["data"]["matchedUser"]["userCalendar"]["submissionCalendar"] = "{bad"
        with self.assertRaises(leetcode_api.LeetCodeAPIError):
            leetcode_api.normalize_response(body, [])

    def test_year_calendars_merged(self):
        body = mock_response(calendar={"1767225600": 1})
        body["data"]["matchedUser"]["cal2025"] = {"submissionCalendar": json.dumps({"1735689600": 4})}
        raw = leetcode_api.normalize_response(body, [2025])
        self.assertEqual(raw["calendar"]["submissions"], {1767225600: 1, 1735689600: 4})

    def test_http_error_and_timeout(self):
        import requests
        session = mock.Mock()
        session.post.side_effect = requests.Timeout()
        with mock.patch("time.sleep"), self.assertRaises(leetcode_api.LeetCodeAPIError):
            leetcode_api.fetch_profile("x", session=session)
        self.assertEqual(session.post.call_count, leetcode_api.MAX_ATTEMPTS)

        resp = mock.Mock(status_code=200, headers={})
        resp.json.side_effect = ValueError()
        resp.text = "<html>"
        session = mock.Mock()
        session.post.return_value = resp
        with self.assertRaises(leetcode_api.LeetCodeAPIError):
            leetcode_api.fetch_profile("x", session=session)

    def test_rate_limit_retries_then_succeeds(self):
        limited = mock.Mock(status_code=429, headers={})
        ok = mock.Mock(status_code=200, headers={})
        ok.json.return_value = mock_response()
        session = mock.Mock()
        session.post.side_effect = [limited, ok]
        with mock.patch("time.sleep"):
            raw = leetcode_api.fetch_profile("askashh", session=session, today=date(2026, 12, 3))
        self.assertEqual(raw["username"], "askashh")


class SolvedTests(unittest.TestCase):
    def test_stats(self):
        raw = leetcode_api.normalize_response(mock_response(), [])
        s = process_solved_stats(raw)
        self.assertEqual(s["total_solved"], 1007)
        self.assertEqual((s["easy"]["solved"], s["easy"]["total"]), (285, 978))
        self.assertEqual((s["hard"]["solved"], s["hard"]["total"]), (188, 996))
        self.assertAlmostEqual(s["medium"]["progress"], 534 / 2155)

    def test_progress_clamped(self):
        s = process_solved_stats({"solved": {"Easy": 5}, "question_totals": {"Easy": 2}})
        self.assertEqual(s["easy"]["progress"], 1.0)
        self.assertEqual(s["hard"]["progress"], 0.0)


class ContestTests(unittest.TestCase):
    def setUp(self):
        self.history = leetcode_api.normalize_response(mock_response(history=HISTORY), [])["contest_history"]

    def test_sorted_and_attended_only(self):
        h = process_contest_history(self.history)
        self.assertEqual([e["contest"] for e in h], ["Weekly 1", "Biweekly 2"])
        self.assertEqual(h[0]["rating"], 1600)

    def test_highest(self):
        self.assertEqual(calculate_highest_rating(process_contest_history(self.history)), 1750)

    def test_empty(self):
        self.assertEqual(process_contest_history([]), [])
        self.assertIsNone(calculate_highest_rating([]))
        raw = leetcode_api.normalize_response(mock_response(contest=False), [])
        card = build_card_data(raw, today=date(2026, 12, 3))
        self.assertIsNone(card["contest"]["rating"])
        self.assertIsNone(card["contest"]["highest"])


class CalendarTests(unittest.TestCase):
    def test_grid_shape_and_end(self):
        today = date(2026, 12, 3)  # Thursday
        cal = process_activity_calendar({"submissions": {}}, today, 52)
        self.assertEqual(len(cal["weeks"]), 52)
        self.assertTrue(all(len(c) == 7 for c in cal["weeks"][:-1]))
        self.assertEqual(len(cal["weeks"][-1]), 5)  # Sun..Thu
        self.assertEqual(cal["weeks"][-1][-1]["date"], today)
        self.assertEqual(cal["start"].weekday(), 6)  # Sunday
        days = [d["date"] for c in cal["weeks"] for d in c]
        self.assertEqual(len(days), len(set(days)))
        self.assertEqual((days[-1] - days[0]).days + 1, len(days))

    def test_missing_dates_zero(self):
        today = date(2026, 12, 3)
        cal = process_activity_calendar({"submissions": {utc_ts(date(2026, 12, 1)): 7}}, today)
        counts = {d["date"]: d["count"] for c in cal["weeks"] for d in c}
        self.assertEqual(counts[date(2026, 12, 1)], 7)
        self.assertEqual(counts[date(2026, 12, 2)], 0)
        self.assertEqual(cal["total_submissions"], 7)
        self.assertEqual(cal["active_days"], 1)

    def test_leap_year(self):
        today = date(2024, 3, 5)
        cal = process_activity_calendar({"submissions": {utc_ts(date(2024, 2, 29)): 2}}, today)
        counts = {d["date"]: d["count"] for c in cal["weeks"] for d in c}
        self.assertEqual(counts[date(2024, 2, 29)], 2)
        self.assertIn(date(2024, 3, 1), counts)

    def test_timezone_utc(self):
        # 2026-12-01 00:00 UTC must map to 2026-12-01 regardless of local TZ.
        import os, time
        old = os.environ.get("TZ")
        try:
            os.environ["TZ"] = "America/Los_Angeles"
            time.tzset()
            self.assertEqual(ts_to_date(1796083200), date(2026, 12, 1))
        finally:
            if old is None:
                os.environ.pop("TZ")
            else:
                os.environ["TZ"] = old
            time.tzset()

    def test_colors(self):
        self.assertEqual(get_activity_color(0), "#161B22")
        self.assertEqual(get_activity_color(1), "#0E4429")
        self.assertEqual(get_activity_color(2), "#0E4429")
        self.assertEqual(get_activity_color(3), "#006D32")
        self.assertEqual(get_activity_color(5), "#006D32")
        self.assertEqual(get_activity_color(6), "#26A641")
        self.assertEqual(get_activity_color(9), "#26A641")
        self.assertEqual(get_activity_color(10), "#39D353")


if __name__ == "__main__":
    unittest.main()

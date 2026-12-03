import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from unittest import mock

from src import generate_card, leetcode_api
from src.data_processor import build_card_data
from src.svg_renderer import chart_points, render_svg
from tests.test_data_processor import HISTORY, mock_response, utc_ts

NS = "{http://www.w3.org/2000/svg}"
TODAY = date(2026, 12, 3)


def card(**kw):
    raw = leetcode_api.normalize_response(mock_response(**kw), [])
    return build_card_data(raw, today=TODAY)


def find(root, id_):
    return root.find(f".//*[@id='{id_}']")


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.svg = render_svg(card(history=HISTORY, calendar={str(utc_ts(date(2026, 12, 1))): 4}))
        self.root = ET.fromstring(self.svg)

    def test_valid_and_dimensions(self):
        self.assertEqual(self.root.tag, NS + "svg")
        self.assertEqual(self.root.get("width"), "1000")
        self.assertEqual(self.root.get("height"), "430")
        self.assertEqual(self.root.get("viewBox"), "0 0 1000 430")

    def test_sections_exist(self):
        for id_ in ("username", "rank", "solved", "total-solved", "contest",
                    "current-rating", "highest-rating", "activity", "heatmap-cells"):
            self.assertIsNotNone(find(self.root, id_), id_)

    def test_no_duplicate_solved_stats(self):
        self.assertEqual(self.svg.count("285<tspan"), 1)
        self.assertEqual(self.svg.count("534<tspan"), 1)
        self.assertEqual(self.svg.count("188<tspan"), 1)
        self.assertEqual(len(self.root.findall(f".//*[@class='diff-count']")), 3)

    def test_heatmap_cells(self):
        cells = find(self.root, "heatmap-cells").findall(NS + "rect")
        self.assertEqual(len(cells), 51 * 7 + 5)
        titles = [c.find(NS + "title").text for c in cells]
        self.assertIn("2026-12-01: 4 submissions", titles)

    def test_chart_points(self):
        self.assertEqual(len(find(self.root, "rating-points").findall(NS + "circle")), 2)

    def test_empty_data(self):
        raw = {"username": "", "solved": {}, "question_totals": {}, "contest_history": [], "calendar": {}}
        root = ET.fromstring(render_svg(build_card_data(raw, today=TODAY)))
        self.assertIsNone(find(root, "rating-points"))
        self.assertIn("No contest history", ET.tostring(root, encoding="unicode"))

    def test_escaping(self):
        data = card()
        data["username"] = 'a<b>&"c'
        root = ET.fromstring(render_svg(data))
        self.assertEqual(find(root, "username").text, 'a<b>&"c')

    def test_contest_badge(self):
        data = card(history=HISTORY)
        data["contest"]["badge"] = {"name": "Knight", "icon": "data:image/png;base64,AAAA"}
        root = ET.fromstring(render_svg(data))
        badge = find(root, "contest-badge")
        self.assertIn("KNIGHT", ET.tostring(badge, encoding="unicode"))
        self.assertEqual(badge.find(NS + "image").get("href"), "data:image/png;base64,AAAA")
        # text-only fallback when icon download failed
        data["contest"]["badge"] = {"name": "Knight", "icon": None}
        badge = find(ET.fromstring(render_svg(data)), "contest-badge")
        self.assertIsNone(badge.find(NS + "image"))
        # no badge at all
        self.assertIsNone(find(self.root, "contest-badge"))

    def test_chart_edge_cases(self):
        self.assertEqual(chart_points([], 0, 0, 100, 50), [])
        self.assertEqual(chart_points([1500], 0, 0, 100, 50), [(50, 25)])
        self.assertEqual(chart_points([1500, 1500], 0, 0, 100, 50), [(0, 25), (100, 25)])
        self.assertEqual(chart_points([1000, 2000], 0, 0, 100, 50), [(0, 50), (100, 0)])


class GenerateTests(unittest.TestCase):
    def test_api_failure_preserves_existing_svg(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "card.svg")
            with open(path, "w") as f:
                f.write("<svg xmlns='http://www.w3.org/2000/svg'>old</svg>")
            with mock.patch.object(generate_card, "OUTPUT_PATH", path), \
                 mock.patch.object(generate_card, "fetch_profile",
                                   side_effect=leetcode_api.LeetCodeAPIError("down")):
                self.assertEqual(generate_card.main(), 1)
            with open(path) as f:
                self.assertIn("old", f.read())
            self.assertEqual(os.listdir(d), ["card.svg"])

    def test_success_writes_svg(self):
        raw = leetcode_api.normalize_response(mock_response(history=HISTORY), [])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out", "card.svg")
            with mock.patch.object(generate_card, "OUTPUT_PATH", path), \
                 mock.patch.object(generate_card, "fetch_profile", return_value=raw):
                self.assertEqual(generate_card.main(), 0)
            ET.parse(path)


if __name__ == "__main__":
    unittest.main()

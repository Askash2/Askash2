"""Entry point: fetch LeetCode data, render the card, atomically save it.

Configuration (environment variables, all optional):
  LEETCODE_USERNAME   profile to render            (default: askashh)
  OUTPUT_PATH         where to write the SVG       (default: assets/leetcode-stats.svg)
  CARD_WIDTH/HEIGHT   SVG size in px               (default: 1000 x 430)
  ACTIVITY_WEEKS      heatmap length in weeks      (default: 52)
  LEETCODE_SESSION / LEETCODE_CSRF_TOKEN  optional auth cookies, only if LeetCode
                      ever requires login. Pass them as CI secrets; never commit.
"""

from __future__ import annotations

import os
import sys
import tempfile
import xml.etree.ElementTree as ET

from .badge_icon import fetch_badge_rects
from .data_processor import build_card_data
from .leetcode_api import LeetCodeAPIError, fetch_profile
from .svg_renderer import render_svg

USERNAME = os.environ.get("LEETCODE_USERNAME", "askashh")
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "assets/leetcode-stats.svg")
CARD_WIDTH = int(os.environ.get("CARD_WIDTH", 1000))
CARD_HEIGHT = int(os.environ.get("CARD_HEIGHT", 430))
ACTIVITY_WEEKS = int(os.environ.get("ACTIVITY_WEEKS", 52))


def validate_svg(svg: str) -> None:
    root = ET.fromstring(svg)
    if not root.tag.endswith("svg"):
        raise ValueError("root element is not <svg>")


def write_atomic(path: str, content: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        with open(tmp, encoding="utf-8") as f:
            validate_svg(f.read())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main() -> int:
    try:
        raw = fetch_profile(USERNAME, weeks=ACTIVITY_WEEKS)
        data = build_card_data(raw, weeks=ACTIVITY_WEEKS)
        if data["contest"].get("badge"):
            data["contest"]["badge_icon"] = fetch_badge_rects(data["contest"]["badge"])
        svg = render_svg(data, CARD_WIDTH, CARD_HEIGHT)
        validate_svg(svg)
        write_atomic(OUTPUT_PATH, svg)
    except LeetCodeAPIError as exc:
        print(f"error: LeetCode API: {exc}. Existing card left unchanged.", file=sys.stderr)
        return 1
    except Exception as exc:  # rendering/IO failure: keep the old card
        print(f"error: {type(exc).__name__}: {exc}. Existing card left unchanged.", file=sys.stderr)
        return 1
    s = data["solved"]
    print(f"Wrote {OUTPUT_PATH}: {data['username']} rank {data['ranking']}, "
          f"solved {s['total_solved']}, rating {data['contest']['rating']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

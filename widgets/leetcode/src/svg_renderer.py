"""Render the processed card data as a native SVG document."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from xml.sax.saxutils import escape

BG = "#0D1117"
TEXT = "#F0F6FC"
MUTED = "#8B949E"
BORDER = "#30363D"
ORANGE = "#FFA116"
EMPTY = "#161B22"
DIFF_COLORS = {"easy": "#00B8A3", "medium": "#FFC01E", "hard": "#FF375F"}

SANS = "Segoe UI, Ubuntu, Helvetica Neue, Helvetica, Arial, sans-serif"
MONO = "JetBrains Mono, SFMono-Regular, Consolas, Liberation Mono, Menlo, monospace"

PAD = 32


def _attrs(**kw) -> str:
    parts = []
    for k, v in kw.items():
        if v is None:
            continue
        if isinstance(v, float):
            v = f"{v:.2f}".rstrip("0").rstrip(".")
        parts.append(f'{k.rstrip("_").replace("_", "-")}="{escape(str(v), {chr(34): "&quot;"})}"')
    return " ".join(parts)


def text(x, y, content, size=14, fill=TEXT, family=SANS, weight=None, anchor=None, **kw) -> str:
    return (
        f"<text {_attrs(x=float(x), y=float(y), font_size=size, fill=fill, font_family=family, font_weight=weight, text_anchor=anchor, **kw)}>"
        f"{escape(str(content))}</text>"
    )


def line(x1, y1, x2, y2, stroke=BORDER, width=1, **kw) -> str:
    return f"<line {_attrs(x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2), stroke=stroke, stroke_width=width, **kw)}/>"


def rect(x, y, w, h, fill, rx=0, title=None, **kw) -> str:
    a = _attrs(x=float(x), y=float(y), width=float(w), height=float(h), rx=rx or None, fill=fill, **kw)
    if title:
        return f"<rect {a}><title>{escape(title)}</title></rect>"
    return f"<rect {a}/>"


def circle(cx, cy, r, fill="none", **kw) -> str:
    return f"<circle {_attrs(cx=float(cx), cy=float(cy), r=float(r), fill=fill, **kw)}/>"


def progress_bar(x, y, w, h, progress, color) -> str:
    p = min(max(progress, 0.0), 1.0)
    out = rect(x, y, w, h, EMPTY, rx=h / 2)
    if p > 0:
        out += rect(x, y, max(w * p, h), h, color, rx=h / 2)
    return out


BADGE_COLORS = {"knight": "#7FB3D5", "guardian": "#6FA8E8"}


def badge_emblem(x, y, size, color) -> str:
    """Vector shield emblem. Pure paths: GitHub's CSP blocks <image> inside SVGs."""
    s = size / 40
    def p(*pts):
        return " ".join(f"{'M' if i == 0 else 'L'}{x + px * s:.1f},{y + py * s:.1f}"
                        for i, (px, py) in enumerate(pts)) + " Z"
    shield = p((20, 1), (37, 7), (35, 24), (20, 39), (5, 24), (3, 7))
    inner = p((20, 6), (32, 10.5), (30.5, 23), (20, 33.5), (9.5, 23), (8, 10.5))
    star = p(*[(20 + r * math.sin(a), 19 - r * math.cos(a))
               for k in range(10)
               for a, r in [(k * 3.14159265 / 5, 8 if k % 2 == 0 else 3.4)]])
    return (f'<path d="{shield}" fill="{color}"/>'
            f'<path d="{inner}" fill="{BG}" fill-opacity="0.85"/>'
            f'<path d="{star}" fill="{color}"/>')


def chart_points(ratings, left, top, width, height) -> list[tuple[float, float]]:
    n = len(ratings)
    if n == 0:
        return []
    lo, hi = min(ratings), max(ratings)
    span = hi - lo
    bottom = top + height
    pts = []
    for i, r in enumerate(ratings):
        x = left + (i * width / (n - 1) if n > 1 else width / 2)
        y = bottom - ((r - lo) / span) * height if span else top + height / 2
        pts.append((x, y))
    return pts


def chart_path(points) -> str:
    return " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))


def _fmt_int(v) -> str:
    return f"{int(v):,}" if v is not None else "—"


def _fmt_rating(v) -> str:
    return str(round(v)) if v is not None else "—"


# ---------------------------------------------------------------- sections


def _header(d, width) -> list[str]:
    y = PAD + 20
    out = [
        text(PAD, y, "LeetCode", 22, ORANGE, SANS, "700"),
        text(PAD + 112, y, d["username"], 22, TEXT, SANS, "600", id="username"),
    ]
    out.append(text(width - PAD, y, f"Rank #{_fmt_int(d['ranking'])}", 16, MUTED, MONO, anchor="end", id="rank"))
    return out


def _solved(d, width) -> list[str]:
    s = d["solved"]
    out = ['<g id="solved">']
    cx, cy, r = PAD + 70, 152, 58
    total_q = s["total_questions"] or 0
    p = s["total_solved"] / total_q if total_q else 0
    circ = 2 * math.pi * r
    out.append(circle(cx, cy, r, stroke=EMPTY, stroke_width=8))
    if p > 0:
        out.append(
            circle(cx, cy, r, stroke=ORANGE, stroke_width=8, stroke_linecap="round",
                   stroke_dasharray=f"{circ * min(p, 1):.1f} {circ:.1f}",
                   transform=f"rotate(-90 {cx} {cy})")
        )
    out.append(text(cx, cy + 6, _fmt_int(s["total_solved"]), 28, TEXT, MONO, "700", anchor="middle", id="total-solved"))
    out.append(text(cx, cy + 26, "SOLVED", 11, MUTED, SANS, "600", anchor="middle", letter_spacing="1.5"))

    bx, bw = PAD + 190, width - PAD - (PAD + 190)
    label_w, count_w = 90, 130
    bar_x, bar_w = bx + label_w, bw - label_w - count_w
    for i, diff in enumerate(("easy", "medium", "hard")):
        row = s[diff]
        y = 112 + i * 40
        color = DIFF_COLORS[diff]
        out.append(text(bx, y + 5, diff.capitalize(), 15, color, SANS, "600"))
        out.append(progress_bar(bar_x, y - 4, bar_w, 8, row["progress"], color))
        out.append(
            f'<text {_attrs(x=float(bx + bw), y=float(y + 5), font_family=MONO, font_size=15, fill=TEXT, text_anchor="end", class_="diff-count")}>'
            f'{row["solved"]}<tspan fill="{MUTED}"> / {row["total"]}</tspan></text>'
        )
    out.append("</g>")
    return out


def _contest(d, x, y, w, h) -> list[str]:
    c = d["contest"]
    out = ['<g id="contest">', text(x, y, "CONTEST RATING", 12, MUTED, SANS, "600", letter_spacing="1.5")]
    badge = c.get("badge")
    shift = 0
    if badge:
        color = BADGE_COLORS.get(badge.lower(), ORANGE)
        out.append(f'<g id="contest-badge"><title>{escape(badge)} contest badge</title>')
        icon = c.get("badge_icon")
        if icon:
            out.append(f'<g transform="translate({x} {y + 6}) scale({40 / 48:.4f})" '
                       f'shape-rendering="crispEdges">{icon}</g>')
        else:
            out.append(badge_emblem(x, y + 8, 38, color))
        out.append(text(x + w, y, badge.upper(), 12, color, SANS, "700",
                        anchor="end", letter_spacing="1.5"))
        out.append("</g>")
        shift = 46
    out.append(text(x + shift, y + 36, _fmt_rating(c["rating"]), 30, TEXT, MONO, "700", id="current-rating"))
    meta = [f"Highest: {_fmt_rating(c['highest'])}"]
    if c.get("global_ranking"):
        meta.append(f"Global #{_fmt_int(c['global_ranking'])}")
    if c.get("top_percentage") is not None:
        meta.append(f"Top {c['top_percentage']}%")
    mx = x + shift + 92
    out.append(text(mx, y + 22, meta[0], 13, ORANGE, MONO, id="highest-rating"))
    out.append(text(mx, y + 38, " · ".join(meta[1:]), 12, MUTED, MONO))

    cy, ch = y + 62, h - 62 - 18
    history = c["history"]
    for i in range(4):
        gy = cy + i * ch / 3
        out.append(line(x, gy, x + w, gy, BORDER, 1, stroke_dasharray="2 4"))
    if not history:
        out.append(text(x + w / 2, cy + ch / 2 + 5, "No contest history", 13, MUTED, MONO, anchor="middle"))
    else:
        ratings = [e["rating"] for e in history]
        lo, hi = min(ratings), max(ratings)
        inner_l, inner_w = x + 6, w - 12
        pts = chart_points(ratings, inner_l, cy + 6, inner_w, ch - 12)
        if len(pts) > 1:
            out.append(f'<path {_attrs(d=chart_path(pts), fill="none", stroke=ORANGE, stroke_width=2, stroke_linejoin="round", id="rating-line")}/>')
        out.append('<g id="rating-points">')
        for (px, py), e in zip(pts, history):
            when = datetime.fromtimestamp(e["timestamp"], timezone.utc).strftime("%Y-%m-%d")
            out.append(
                f'<circle {_attrs(cx=px, cy=py, r=3.0, fill=BG, stroke=ORANGE, stroke_width=2)}>'
                f"<title>{escape(e['contest'])} ({when}): {round(e['rating'])}</title></circle>"
            )
        out.append("</g>")
        out.append(text(x + w, cy - 4, _fmt_rating(hi), 10, MUTED, MONO, anchor="end"))
        if hi != lo:
            out.append(text(x + w, cy + ch + 13, _fmt_rating(lo), 10, MUTED, MONO, anchor="end"))
        first = datetime.fromtimestamp(history[0]["timestamp"], timezone.utc).strftime("%b %Y")
        last = datetime.fromtimestamp(history[-1]["timestamp"], timezone.utc).strftime("%b %Y")
        out.append(text(x, cy + ch + 13, (first if len(history) == 1 else f"{first} – {last}") + f" · {c['attended']} contests", 10, MUTED, MONO))
    out.append("</g>")
    return out


def _heatmap(d, x, y, w) -> list[str]:
    a = d["activity"]
    weeks = a["weeks"]
    out = ['<g id="activity">', text(x, y, f"ACTIVITY (LAST {len(weeks)} WEEKS)", 12, MUTED, SANS, "600", letter_spacing="1.5")]
    out.append(text(x + w, y, f"{_fmt_int(a['total_submissions'])} submissions · {a['active_days']} active days", 12, MUTED, MONO, anchor="end"))

    label_w = 30
    gx, gy = x + label_w, y + 34
    pitch = (w - label_w) / max(len(weeks), 1)
    cell = pitch * 0.82
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(text(x, gy + r * pitch + cell - 1, name, 10, MUTED, MONO))
    last_month = None
    for wi, col in enumerate(weeks):
        if col and col[0]["date"].month != last_month:
            last_month = col[0]["date"].month
            if wi < len(weeks) - 2 and (wi > 0 or col[0]["date"].day <= 7):
                out.append(text(gx + wi * pitch, gy - 8, col[0]["date"].strftime("%b"), 10, MUTED, MONO))
    out.append('<g id="heatmap-cells">')
    for wi, col in enumerate(weeks):
        for ri, day in enumerate(col):
            n = day["count"]
            out.append(rect(gx + wi * pitch, gy + ri * pitch, cell, cell, day["color"], rx=2,
                            title=f"{day['date'].isoformat()}: {n} submission{'s' if n != 1 else ''}"))
    out.append("</g>")

    ly = gy + 7 * pitch + 14
    if a.get("streak") is not None:
        out.append(text(gx, ly + 8, f"Max streak: {a['streak']} days", 11, MUTED, MONO))
    from .data_processor import HEATMAP_COLORS
    lx = x + w - len(HEATMAP_COLORS) * 14 - 30
    out.append(text(lx - 6, ly + 8, "Less", 10, MUTED, MONO, anchor="end"))
    for i, col in enumerate(HEATMAP_COLORS):
        out.append(rect(lx + i * 14, ly, 10, 10, col, rx=2))
    out.append(text(lx + len(HEATMAP_COLORS) * 14 + 2, ly + 8, "More", 10, MUTED, MONO))
    out.append("</g>")
    return out


def render_svg(data: dict, width: int = 1000, height: int = 430) -> str:
    divider_y = 240
    left_w = 330
    body = [
        rect(0.5, 0.5, width - 1, height - 1, BG, rx=10, stroke=BORDER),
        *_header(data, width),
        *_solved(data, width),
        line(PAD, divider_y, width - PAD, divider_y),
        *_contest(data, PAD, divider_y + 34, left_w, height - divider_y - 34 - 20),
        *_heatmap(data, PAD + left_w + 44, divider_y + 34, width - 2 * PAD - left_w - 44),
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="LeetCode statistics for {escape(data["username"], {chr(34): "&quot;"})}">\n'
        f"<title>LeetCode statistics: {escape(data['username'])}</title>\n"
        + "\n".join(body)
        + "\n</svg>\n"
    )

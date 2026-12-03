"""Convert LeetCode's contest badge PNG into pure SVG rectangles.

GitHub serves README SVGs with ``Content-Security-Policy: default-src 'none'``,
which blocks every <image> inside the SVG (even base64 data URIs). Vector
<rect> "pixels" are not affected, so the real badge is traced into rectangles.
PNG decoding uses only the standard library (8-bit RGBA/RGB, non-interlaced).
"""

from __future__ import annotations

import struct
import zlib

import requests

GRID = 48  # traced resolution (pixels per side)


class BadgeIconError(ValueError):
    pass


def decode_png(data: bytes) -> tuple[int, int, list[list[tuple[int, int, int, int]]]]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise BadgeIconError("not a PNG")
    pos, idat, header = 8, b"", None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"IEND":
            break
    if header is None:
        raise BadgeIconError("missing IHDR")
    width, height, depth, ctype, _, _, interlace = header
    channels = {6: 4, 2: 3}.get(ctype)
    if depth != 8 or channels is None or interlace:
        raise BadgeIconError(f"unsupported PNG (depth={depth}, type={ctype}, interlace={interlace})")

    raw = zlib.decompress(idat)
    stride = width * channels
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(height):
        ftype, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - channels] if x >= channels else 0
            b = prev[x]
            c = prev[x - channels] if x >= channels else 0
            if ftype == 1:
                line[x] = (line[x] + a) & 0xFF
            elif ftype == 2:
                line[x] = (line[x] + b) & 0xFF
            elif ftype == 3:
                line[x] = (line[x] + (a + b) // 2) & 0xFF
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
            elif ftype != 0:
                raise BadgeIconError(f"bad filter {ftype}")
        prev = line
        px = [tuple(line[k:k + channels]) for k in range(0, stride, channels)]
        rows.append([p if channels == 4 else p + (255,) for p in px])
    return width, height, rows


def downsample(width, height, rows, size=GRID):
    """Box-filter to size x size with alpha-weighted colour averaging."""
    out = []
    for gy in range(size):
        y0, y1 = gy * height // size, max((gy + 1) * height // size, gy * height // size + 1)
        line = []
        for gx in range(size):
            x0, x1 = gx * width // size, max((gx + 1) * width // size, gx * width // size + 1)
            r = g = b = a = n = 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    pr, pg, pb, pa = rows[y][x]
                    r += pr * pa; g += pg * pa; b += pb * pa; a += pa; n += 1
            line.append((r // a, g // a, b // a, a // n) if a else (0, 0, 0, 0))
        out.append(line)
    return out


def _quant(p):
    r, g, b, a = p
    q = lambda v: min(255, (v + 4) // 8 * 8)
    alpha = round(a / 255 * 10) / 10
    return (q(r), q(g), q(b), alpha)


def png_to_rects(data: bytes, size=GRID) -> str:
    """Return an SVG fragment in a size x size unit coordinate system."""
    grid = downsample(*decode_png(data), size=size)
    parts = []
    for y, line in enumerate(grid):
        x = 0
        while x < size:
            p = _quant(line[x])
            run = 1
            while x + run < size and _quant(line[x + run]) == p:
                run += 1
            if p[3] > 0:
                op = "" if p[3] >= 1 else f' fill-opacity="{p[3]:g}"'
                parts.append(f'<rect x="{x}" y="{y}" width="{run}" height="1" '
                             f'fill="#{p[0]:02X}{p[1]:02X}{p[2]:02X}"{op}/>')
            x += run
    return "".join(parts)


def fetch_badge_rects(name: str, timeout: float = 20) -> str | None:
    """Download the official badge for ``name`` and trace it. None on any failure."""
    slug = "".join(ch for ch in name.lower() if ch.isalnum())
    url = f"https://leetcode.com/static/images/badges/{slug}.png"
    try:
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=timeout)
        if resp.status_code != 200 or len(resp.content) > 1024 * 1024:
            return None
        return png_to_rects(resp.content)
    except (requests.RequestException, BadgeIconError, zlib.error, struct.error, IndexError):
        return None

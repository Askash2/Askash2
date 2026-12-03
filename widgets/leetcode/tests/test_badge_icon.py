import struct
import unittest
import zlib

from src.badge_icon import BadgeIconError, decode_png, png_to_rects


def make_png(w, h, pixels, filt=0):
    raw = b"".join(bytes([filt]) + bytes(c for p in pixels[y * w:(y + 1) * w] for c in p) for y in range(h))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class BadgeIconTests(unittest.TestCase):
    def test_decode(self):
        px = [(255, 0, 0, 255), (0, 0, 255, 128), (0, 0, 0, 0), (10, 20, 30, 255)]
        w, h, rows = decode_png(make_png(2, 2, px))
        self.assertEqual((w, h), (2, 2))
        self.assertEqual(rows, [px[:2], px[2:]])

    def test_rects(self):
        px = [(255, 0, 0, 255)] * 2 + [(0, 0, 0, 0)] * 2
        svg = png_to_rects(make_png(2, 2, px), size=2)
        self.assertEqual(svg.count("<rect"), 1)  # red run merged, transparent row skipped
        self.assertIn('width="2"', svg)
        self.assertIn("#FF0000", svg)

    def test_not_png(self):
        with self.assertRaises(BadgeIconError):
            decode_png(b"GIF89a")


if __name__ == "__main__":
    unittest.main()

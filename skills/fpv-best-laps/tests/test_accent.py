"""Overlay accent colour: the BLASTAAA logo blue by default, any hex colour with --accent, and no yellow
left behind in either renderer."""
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from fpvlaps.render import ACCENT, parse_accent  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "overlay" / "index.html"


class Accent(unittest.TestCase):
    def test_default_is_the_logo_blue(self):
        self.assertEqual(parse_accent(ACCENT), (1, 150, 209))

    def test_hex_forms(self):
        self.assertEqual(parse_accent("#FFD21F"), (255, 210, 31))
        self.assertEqual(parse_accent("0196d1"), (1, 150, 209))

    def test_bad_colour_is_refused(self):
        for bad in ("blue", "#12345", "#GGGGGG"):
            with self.assertRaises(SystemExit):
                parse_accent(bad)

    def test_template_has_no_fixed_yellow(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("#ffd21f", html.lower())
        self.assertNotIn("255,210,31", html.replace(" ", ""))
        self.assertIn("__ACCENT__", html)
        self.assertIn("__ACCENT_RGB__", html)


if __name__ == "__main__":
    unittest.main()

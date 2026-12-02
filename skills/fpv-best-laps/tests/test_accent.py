"""Overlay accent colour: config.OVERLAY_ACCENT (yellow) by default, a machine's own colour from
fpvlaps.local.json, a per-render --accent, and no fixed colour left in the HyperFrames template."""
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import fpvlaps.config as cfg  # noqa: E402
from fpvlaps.render import default_accent, parse_accent  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "overlay" / "index.html"
_spec = importlib.util.spec_from_file_location("fpvlaps_cli", SCRIPTS / "fpvlaps.py")
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


class Accent(unittest.TestCase):
    def test_default_is_yellow(self):
        self.assertEqual(parse_accent(default_accent()), (255, 210, 31))

    def test_hex_forms(self):
        self.assertEqual(parse_accent("#0196D1"), (1, 150, 209))
        self.assertEqual(parse_accent("ffd21f"), (255, 210, 31))

    def test_bad_colour_is_refused(self):
        for bad in ("blue", "#12345", "#GGGGGG"):
            with self.assertRaises(SystemExit):
                parse_accent(bad)

    def test_template_has_no_fixed_colour(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("#ffd21f", html.lower())
        self.assertNotIn("255,210,31", html.replace(" ", ""))
        self.assertIn("__ACCENT__", html)
        self.assertIn("__ACCENT_RGB__", html)


class LocalConfig(unittest.TestCase):
    def setUp(self):
        self.saved = cfg.OVERLAY_ACCENT

    def tearDown(self):
        cfg.OVERLAY_ACCENT = self.saved

    def test_machine_colour_from_local_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "fpvlaps.local.json"
            f.write_text(json.dumps({"OVERLAY_ACCENT": "#0196D1"}), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                done = cli.apply_local_config(cfg, f)
        self.assertEqual(default_accent(), "#0196D1")
        self.assertEqual(done["OVERLAY_ACCENT"]["default"], "#FFD21F")

    def test_no_file_changes_nothing(self):
        self.assertEqual(cli.apply_local_config(cfg, Path(tempfile.gettempdir()) / "no-such-file.json"), {})
        self.assertEqual(default_accent(), "#FFD21F")

    def test_unknown_setting_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "fpvlaps.local.json"
            f.write_text(json.dumps({"NOT_A_SETTING": 1}), encoding="utf-8")
            with self.assertRaises(SystemExit):
                cli.apply_local_config(cfg, f)


if __name__ == "__main__":
    unittest.main()

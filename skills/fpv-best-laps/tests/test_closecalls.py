"""Unit tests for close calls (laps clean only just, only with a relaxed setting, or much faster than the
rest), recorded --set overrides, and OSD timer dropouts (the post-disarm STATS screen)."""
import sys
import unittest
from pathlib import Path

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from fpvlaps.closecalls import close_calls, lap_flags, lines  # noqa: E402
from fpvlaps.osd import timer_dropouts  # noqa: E402
from fpvlaps.runs import best_windows, clean_runs  # noqa: E402

FPS = 60.0


def lap(start, length=390, cost=0.30, fit=(0.8, 0.8), clean=True, video="hdz_226"):
    return dict(video=video, start=start, end=start + length, time=round(length / FPS, 3), cost=cost,
                fit=list(fit), clean=clean, reason="" if clean else "off-line/crash")


def result(laps, thr=0.38, overrides=None):
    R = dict(fps=FPS, laps_per_result=3, clean_cost_threshold=thr, laps=laps,
             best=best_windows(laps, n=3), runs=clean_runs(laps), overrides=overrides or {})
    R["close_calls"] = close_calls(R, fit_min=0.55)
    return R


class LapFlags(unittest.TestCase):
    def test_clear_margin_is_not_a_close_call(self):
        self.assertEqual(lap_flags(lap(0), 0.38, 0.55, 6.5, {}), [])

    def test_cost_just_under_the_limit(self):
        why = lap_flags(lap(0, cost=0.379), 0.38, 0.55, 6.5, {})
        self.assertEqual(len(why), 1)
        self.assertIn("within 0.02 of the clean limit", why[0])

    def test_clean_only_with_a_relaxed_setting(self):
        why = lap_flags(lap(0, cost=0.43, fit=(0.8, 0.50)), 0.45, 0.48, 6.5,
                        {"CLEAN_COST_MAX": 0.38, "GATE_FIT_MIN": 0.55})
        self.assertTrue(any("CLEAN_COST_MAX relaxed" in w for w in why))
        self.assertTrue(any("GATE_FIT_MIN relaxed" in w for w in why))

    def test_near_the_default_limit_while_it_is_relaxed(self):
        why = lap_flags(lap(0, cost=0.3795), 0.45, 0.55, 6.5, {"CLEAN_COST_MAX": 0.38})
        self.assertTrue(why and "of the clean limit 0.380" in why[0])

    def test_gate_pass_only_just(self):
        why = lap_flags(lap(0, fit=(0.58, 0.9)), 0.38, 0.55, 6.5, {})
        self.assertTrue(why and "lap start only just looks like a gate pass" in why[0])

    def test_fast_outlier(self):
        why = lap_flags(lap(0, length=347), 0.38, 0.55, 6.4, {})       # 5.78 s vs 6.4 s median
        self.assertTrue(why and why[0].startswith("fast: 5.78s"))


class CloseCalls(unittest.TestCase):
    def test_track5_hdz226_run(self):
        """hdz_226 on Track 5: two clear laps, then a 5.78 s lap clean only with both limits relaxed."""
        laps = [lap(1765, 365, 0.344), lap(2130, 370, 0.346), lap(2500, 347, 0.429, (0.8, 0.50)),
                lap(100, 390, video="hdz_215"), lap(490, 395, video="hdz_215"), lap(885, 400, video="hdz_215")]
        R = result(laps, thr=0.45, overrides={"CLEAN_COST_MAX": dict(default=0.38, value=0.45),
                                               "GATE_FIT_MIN": dict(default=0.55, value=0.48)})
        rows = R["close_calls"]
        firsts = [r for r in rows if not r["repeat"]]
        self.assertEqual([(r["video"], r["lap"], r["start"]) for r in firsts], [("hdz_226", 3, 2500)])
        self.assertEqual(firsts[0]["where"], "Rank 1")
        self.assertEqual(len(firsts[0]["reasons"]), 3)               # cost, fit, fast
        self.assertTrue(any(r["repeat"] for r in rows))              # the same lap again in its run
        text = "\n".join(lines(R))
        self.assertIn("## Close calls", text)
        self.assertEqual(text.count("| Rank 1 | 3 | 2500 -> 2847"), 1)

    def test_none(self):
        R = result([lap(0), lap(390), lap(780)])
        self.assertEqual(R["close_calls"], [])
        self.assertIn("None:", "\n".join(lines(R)))


class TimerDropouts(unittest.TestCase):
    def test_stats_screen_but_not_single_misses(self):
        step = 3                                            # OCR every 3 frames at 60 fps: 20 samples / s
        secs = np.arange(400, dtype=float) / 20
        secs[50] = np.nan                                   # one OCR miss
        secs[100:101] = np.nan
        secs[200:230] = np.nan                              # 1.5 s STATS screen
        out = timer_dropouts(secs, FPS, step)
        self.assertEqual(out, [(600, 689)])

    def test_unreadable_start_and_end_are_not_dropouts(self):
        secs = np.full(100, np.nan)
        secs[40:60] = 1.0
        self.assertEqual(timer_dropouts(secs, FPS, 3), [])


if __name__ == "__main__":
    unittest.main()

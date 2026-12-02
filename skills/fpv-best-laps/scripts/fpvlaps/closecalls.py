"""Close calls: laps in a ranked result or a run that count as clean, but only just, or only because a
setting was relaxed, or that are much faster than the pilot's other clean laps. The footage alone doesn't
settle them, so the report lists each one with the frames to look at; a human (the pilot) decides."""
import numpy as np

COST_MARGIN = 0.02        # match cost this close under the clean limit
FIT_MARGIN = 0.05         # gate-pass fit this close over GATE_FIT_MIN
FAST = 0.95               # lap time under this share of the median clean lap


def lap_flags(l, clean_thr, fit_min, median, defaults):
    """Why lap `l` (clean) is a close call; [] if it isn't. `defaults`: {NAME: default} of settings that
    were changed for this run (--set), to tell 'clean only with a relaxed setting'."""
    why = []
    d_cost = defaults.get("CLEAN_COST_MAX")
    if d_cost is not None and l["cost"] > d_cost:
        why.append(f"clean only with CLEAN_COST_MAX relaxed (match cost {l['cost']:.3f} > default {d_cost})")
    else:
        limit = min(clean_thr, d_cost) if d_cost is not None else clean_thr     # the stricter, default one
        if limit - l["cost"] <= COST_MARGIN:
            why.append(f"match cost {l['cost']:.3f} is within {COST_MARGIN} of the clean limit {limit:.3f}")
    fit = min(l["fit"])
    d_fit = defaults.get("GATE_FIT_MIN")
    if d_fit is not None and fit < d_fit:
        why.append(f"clean only with GATE_FIT_MIN relaxed (gate-pass fit {fit:.2f} < default {d_fit})")
    elif fit - fit_min <= FIT_MARGIN:
        which = "start" if l["fit"][0] <= l["fit"][1] else "end"
        why.append(f"lap {which} only just looks like a gate pass (fit {fit:.2f}, limit {fit_min})")
    if median and l["time"] < FAST * median:
        why.append(f"fast: {l['time']:.2f}s is {100 * (1 - l['time'] / median):.0f}% under the median clean lap "
                   f"{median:.2f}s (cut corner, skipped or re-flown gate?)")
    return why


def close_calls(R, fit_min):
    """Rows (where, video, lap, start, end, time, reasons) for every close call in R's ranks and runs."""
    clean = [l["time"] for l in R["laps"] if l["clean"]]
    median = float(np.median(clean)) if clean else None
    defaults = {k: v["default"] for k, v in (R.get("overrides") or {}).items()}
    by_key = {(l["video"], l["start"]): l for l in R["laps"]}
    rows, seen = [], set()

    def add(where, video, laps):
        for i, l in enumerate(laps, 1):
            why = lap_flags(l, R["clean_cost_threshold"], fit_min, median, defaults)
            if why:
                rows.append(dict(where=where, video=video, lap=i, start=l["start"], end=l["end"],
                                 time=l["time"], reasons=why, repeat=(video, l["start"]) in seen))
                seen.add((video, l["start"]))

    for k, w in enumerate(R.get("best") or [], 1):
        add(f"Rank {k}", w["video"], w["laps"])
    n = R.get("laps_per_result") or 3
    for r in R.get("runs") or []:
        if r["n"] >= n:
            laps = [by_key[(r["video"], c)] for c in r["crossings"][:-1] if (r["video"], c) in by_key]
            add(f"Run {r['video']}@{r['start'] / R['fps']:.1f}s", r["video"], laps)
    return rows


def lines(R):
    """The report section."""
    rows = [r for r in R.get("close_calls") or [] if not r["repeat"]]
    fps = R["fps"]
    if not rows:
        return ["## Close calls", "", "None: every lap in the ranks and runs is clean with a clear margin.", ""]
    L = ["## Close calls", "",
         "Laps that count as clean, but only just, only with a relaxed setting, or that are much faster than "
         "the rest. Look at the frames before trusting them; if the pilot confirms one, keep the flag and say "
         "\"clean on the pilot's word\" in the report.", "",
         "| Where | Lap | Frames | Video time | Time | Why |", "|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['where']} | {r['lap']} | {r['start']} -> {r['end']} | {r['start'] / fps:.2f}s -> "
                 f"{r['end'] / fps:.2f}s | {r['time']:.2f}s | " + "; ".join(r["reasons"]) + " |")
    return L + [""]

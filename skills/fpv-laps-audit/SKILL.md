---
name: fpv-laps-audit
description: Independent verification of fpv-best-laps results before they are trusted, rendered, posted or submitted. Checks the inputs (undecodable files, duplicate exports, mixed quads), pins the start-gate anchor from a rough time, settles the real lap length, then audits the ranked result with evidence that doesn't come from the tool itself (frame-by-frame crossing pictures, crash-at-the-gate context, an independent high-resolution recount, render sync) and writes a verification table. Use it alongside fpv-best-laps whenever a lap result matters, when the footage is unusual (no parked start, .ts files, 90 fps, outdoor/grass track, several quads, edited exports), when fpvlaps warns ("reference lap looks wrong", "Check before trusting"), or when someone asks "is this time right?", "verify/audit/check my laps".
compatibility: Runs with the same Python environment as fpv-best-laps (opencv, numpy) plus ffmpeg/ffprobe on PATH. Finds fpvlaps.py next to it (../fpv-best-laps), above the current folder, or via $FPVLAPS_SCRIPTS.
---

# FPV lap-result audit

fpv-best-laps times laps; this skill checks them. The tool's output is a **claim**. Treat it as
verified only when evidence that doesn't come from the tool agrees with it, and say exactly which
checks were done.

`<audit>` = `<this folder>/scripts/fpvaudit.py`, `<fpv>` = `fpv-best-laps/scripts/fpvlaps.py`, run with
the fpv-best-laps Python (`.fpvlaps-venv/bin/python`; Windows: `.fpvlaps-venv\Scripts\python.exe`).
On Windows set `PYTHONUTF8=1` for the session (PowerShell: `$env:PYTHONUTF8 = "1"`) so non-ASCII text
in reports and output can't hit the cp1252 console encoding. Times accept `83.5`, `1:23.5` or `f7470`
(a frame number). Every audit command decodes frames **in order from frame 0** with its own reader,
so its frame numbers and pictures don't depend on the tool's reader.

## Evidence grades

| Grade | What | Counts as verification? |
|---|---|---|
| **A** | You looking at the source frames (sheets from `sheet`, `context`, `recount`, fpvlaps' own `sheets/*.jpg`) | Yes |
| **B** | Independent code: `recount` (colour, higher resolution, own template), `clipcheck` | Yes, as a second opinion; confirm its sheet by eye |
| **C** | The tool's own data: `period`, `recur`, `chain`, laps.csv costs | **No**: only for finding candidates and explaining warnings |

Never call a result verified on grade C evidence. If you can't view images, say so; A-grade checks
then fall to the pilot.

## Workflow

### 1. Inputs, before analysing
DVR `.ts` files: copy them to `.mp4` first, losslessly, into a **new** folder (originals untouched):
```bash
<audit> remux "<ts folder>" "<new mp4 folder>"     # checks each copy has the same frame count
```
Do this even where OpenCV opens `.ts`: in a raw `.ts`, ffmpeg's time-based cut (used for the clip) and
OpenCV's frame numbering (used for timing) were measured to disagree, which would put the rendered
overlay out of step. Then analyse the `.mp4` folder.
```bash
<audit> probe "<folder>"            # writes fpvlaps-work/<folder name>/sheets/probe.jpg
```
- **`opencv:FAIL`**: this machine can't decode the file (e.g. HEVC in .ts with pip OpenCV on macOS), so
  fpvlaps can't either. Remux losslessly **into a new folder** with the printed ffmpeg command, then
  `probe` the new folder and check the frame counts match the originals.
- **Same flight twice / probably an export of the other**: keep one, preferably the raw DVR file
  (exact frame rate, square pixels, no colour edits). Two copies of a flight double-count its laps.
- **Look at the probe sheet** (one row per video). Different OSD craft names (e.g. `BLASTAA HUMMER` vs
  `BLASTAA UDL`) or camera colours mean **different quads: one quad per batch**. Laps are matched
  against one reference camera view; other cameras give 0-1 clean laps and drag the batch's chaining
  check below 70% (measured: 67% mixed, 87% with one quad). Make one folder per quad (move the
  remuxed copies; symlinks work on macOS/Linux; never move the originals).

### 2. Anchor and lap length (no parked start, or any doubt)
Ask the pilot roughly when a clean start-gate pass happens. Then:
```bash
<audit> sheet "<video>" --from 1:59 --to 2:02 --step 6          # coarse
<audit> sheet "<video>" --from 119.9 --to 120.3 --step 1         # every frame
```
- Pick a **flying** pass (not the launch from the pad: its approach differs and later laps won't match
  it), at least 1.5 laps before the video ends, on a lap the pilot calls clean.
- **Not the first pass after any takeoff**, a re-arm after a crash included. Laps right after a launch
  are often flown differently (measured on RaceGOW 6 Track 5: 0.4-0.8 s short); as the reference, such a
  lap made 104 of 106 laps fail. Take the same gate one lap later.
- **Check the pilot's time against the footage**: sheet the laps after it at ~1 frame/s. A given "good
  lap" can be a relaunch pass followed by a crash (Track 5: crash 3 s later, the clean laps in the next
  flight). The pass still identifies the start gate; anchor in the flight that holds the clean laps.
- **Define the crossing event in words** and use it everywhere, e.g. "first frame after the pink gate's
  left leg leaves the picture". Lap splits move by up to ~0.1 s depending on the event chosen; totals
  don't.
- If two gates are passed within ~0.5 s of each other (e.g. an arch then the start gate), note it:
  see the REFINE_SEARCH row in the table below.

Lap length, after `<fpv> extract`:
```bash
<audit> sheet "<video>" --from <launch> --to <end> --step 60     # flight overview, 1 frame/s at 60 fps
<audit> period "<work>"                                          # grade C: how the footage repeats
```
Decide the lap from the pilot's account ("3 laps after 16.7 s") and the overview (where the flight
starts, crashes and ends), then check `period`. `period` marks crashes from the OSD: the post-disarm
STATS screen hides the timer for 1-2 s ("OSD timer hidden ... at 42.8-44.2s"), and splits the flying
spans there. Motion alone doesn't see them: the tumble and the relaunch keep the picture moving
(measured: four crashes inside one "flying 11-109 s" span). No OSD timer: look for STATS screens yourself. If the tool's period is ~2x or ~0.5x the real lap
(measured: 9.9 s for 4.9 s laps; 21.7 s for 10.8 s laps), analyse with `--lap-range LO-HI` around the
real lap. Single short videos can show odd periods; judge the batch.

`recur <work> VIDEO:FRAME` (grade C) lists where a candidate crossing view comes back; gaps of about
one lap are tagged `[1 lap]`. Repeats at those gaps support the frame. Look-alike gates (pipe squares
of the same size and height) match too, at gaps that aren't whole laps. Outdoors on grass nearly
everything matches (it prints a warning): look.

### 3. Analyse
```bash
<fpv> analyze --videos "<batch>" --anchor VIDEO:FRAME [--lap-range LO-HI] [--set NAME=VALUE]
```

### 4. Audit the result (before rendering)
For rank 1, and for every rank you might fall back to:

1. **Crossings (A)**: open `sheets/rankN_crossings.jpg`. Every row must show the **same event at the
   same gate**. Different gates in different rows = misplaced crossings, not a valid result.
2. **Context (A)**: `<audit> context <work> --rank N` -> `sheets/rankN_context.jpg`, each crossing from
   -1 s to +2 s. A row that ends in a tumble, stats screen, sky or grass close-up is a **crash at the
   gate**: the lap it ends doesn't count, even if laps.csv says clean (motion-only arming can't see
   it; measured on outdoor footage). Also check the first row isn't the launch from the pad unless the
   rules count that lap.
3. **Recount (B)**: `<audit> recount <work> --rank N --template VIDEO:FRAME` with the anchor **you
   confirmed by eye** (the default template is the tool's own reference start, which can itself be on
   the wrong gate). It re-finds each crossing with its own colour, higher-resolution matching.
   - AGREE: total within 3 frames (or 0.05 s) and every crossing a clear peak.
   - "no clear peak" / "AT SEARCH EDGE": that crossing doesn't look like the template (wrong gate,
     different approach, crash). Look at `sheets/rankN_recount.jpg`.
   - Splits may differ by ~0.1 s where the gate pass looks different lap to lap; the total is what
     the recount checks.
   - A DISAGREE that comes with "weak match at crossing(s) ..." may be the recount's own miss
     (measured: +10 frames at a crossing the pictures put 3 frames off). The frames decide (`crossings`).
4. **Warnings**: "reference lap looks wrong" -> `<audit> chain <work>` (grade C) first. One video far
   below the others = that video differs (other quad, crash-heavy flight): drop it and re-run before
   re-anchoring. "Check before trusting" -> steps 1-3 decide.

**Accept a rank** only if 1 and 2 pass and 3 agrees (or you explain a split-only difference). Otherwise
fix the cause and re-run, or fall back to the next rank that passes, and say why. When 1 and 2 pass
and the only problem is crossings a few frames off, pin all four crossings by eye with one event and
render with `fpvlaps.py render --rank N --crossings F0,F1,F2,F3`. Then `clipcheck` checks the clip against
those frames.
```bash
<audit> crossings <work> --rank N                  # every frame around each crossing, large: sheets/rankN_crossings_f1_*.jpg
<audit> crossings <work> --rank N --frames F0,F1,F2,F3   # the same around your picks, to check them
```
Pick one event every block shows. When one pass is angled or low (no head-on view of the gate), use an
event all passes share, e.g. "first frame after the bottom bar leaves the picture".

**Close calls**: `report.md` lists laps in the ranks and runs that are clean only just (cost within 0.02
of the limit, gate-pass fit within 0.05), only because of a `--set` that relaxed a limit, or more than 5%
faster than the median clean lap. Look at each one's frames; add an unusual gate pass (low, angled, a bar
filling the picture, a wobble after) or a `coursecheck` row that drifts. A close call the frames don't
settle needs the pilot's word; keep the flag (`render --note`) and report it.

**Course check (A)** when the track's 3D layout is known (`fpvlaps.py analyze --track-data racegow:N`):
`<audit> coursecheck <work> --rank N` (or `--run`) writes `sheets/rankN_course.jpg`: one row per lap, one
column per gate at its predicted moment. Each column must show the same gate in every row; one row that
shows something else is a skipped or re-flown gate on that lap. The moments come from the layout's racing
line at constant speed, so they're a few % of a lap off: read each tile as "about to pass / passing".
This replaces "gate-by-gate vs the organiser's flythrough" in the Not-verified row.

**Runs of any length** (`fpvlaps.py render --run VIDEO@TIME`): `context`, `recount` and `clipcheck` take the
same `--run VIDEO@TIME [--max-laps N]` instead of `--rank`, and write `sheets/run_<video>_f<frame>_*.jpg`.
Audit every crossing of the run the same way; a long run has more crossings where a crash or a missed
gate can hide. If you use a recount template from a flying lap and the run's first crossing is a straight
approach after a launch (or the other way round), judge that crossing with a matching template.

### 5. After rendering
```bash
<audit> clipcheck <work> --rank N     # (B) clip frames at the overlay's gate times = analysed crossings
```
It also saves `sheets/rankN_lastframe.jpg` (A): the overlay's total and lap times there must equal
`report.md`.
`IN SYNC` allows +-1 frame (a constant 1-frame offset from 89.996-vs-90 fps rounding was measured and
doesn't change lap times).

### 6. Report
Give the result and this table, filled in honestly:

| Check | Grade | Result |
|---|---|---|
| Inputs (probe) | A/C | e.g. 2 duplicates removed; 1 quad per batch; .ts remuxed, counts match |
| Anchor | A | VIDEO:FRAME, event definition, pilot's rough time |
| Lap length | A + C | pilot's account, overview, period |
| Crossings sheet rank N | A | all rows same event? |
| Context rank N | A | no crash at any crossing? |
| Recount | B | tool X.XXs vs recount Y.YYs, verdict |
| Close calls | A | each lap, why, and settled by frames / "clean on the pilot's word" |
| Render | A + B | clipcheck in sync; last-frame overlay matches |
| **Not verified** | - | gate-by-gate course vs the organiser's flythrough; absolute timing vs an official timer; laps outside the checked ranks |

Lap times are only as exact as the crossing definition: about +-2 frames per crossing; totals are
steadier than splits. For a fully independent human check, the pilot can mark the 4 crossings in
[Video Lap Tracking Lab](https://zerotasteguy.github.io/vltl/) without seeing these numbers.

## Known causes (measured)

| Symptom | Cause | Fix |
|---|---|---|
| "reference lap looks wrong", typical lap ~2x the real lap, few clean laps | Laps shorter than the period range (old default floor 5 s) | `--lap-range 3-15` (any range holding the real lap) |
| Period ~2x real on long outdoor laps | Two laps look more alike than one | `--lap-range` capped below 2x the lap |
| Crossing rows alternate between two gates ~0.4 s apart; a wrong rank 1 | Crossing alignment search (`REFINE_SEARCH` = 45 frames = 0.5 s at 90 fps) reaches the neighbouring gate | `--set REFINE_SEARCH=20` (less than the gap between the gates, in frames) |
| One video: many laps, 0 clean, chaining far below the others | Different quad/camera in the batch | One quad per batch |
| "reference lap looks wrong", 2 clean laps of 100+, costs 0.54-0.62 (right gate) | Anchor on the first pass after a launch: that lap was flown short | Anchor the same gate one lap later (RaceGOW 6 Track 5) |
| Layout-only run finds a gate but can't prove it's the start gate | Pipe-only layout, several identical openings (Track 5: six low squares) | The pilot confirms the gate: good-lap time or a pick from pictures |
| Few clean laps in every video, rejections mostly `cost 0.39-0.45 > 0.38`; the only result is the anchor's own flight | Clean-cost threshold clamped at `CLEAN_COST_MAX` = 0.38 against a one-lap reference (measured: 20 of 141 laps clean) | `--set CLEAN_COST_MAX=0.45` (measured: 65 of 141), then audit every rank you use; laps that start right after a relaunch or end next to a crash need `context` |
| A clean lap 1 s before a tumble or stats screen | Crash on the next lap, after the gate was passed | Not a crash at the gate: check frame by frame that the crossing itself flies on normally, then keep the lap |
| A "clean" lap ending in a crash at the gate | No readable OSD timer; motion can't see the disarm | `context` check; reject the lap |
| Rank 1 starts right after launch from the pad | Launch pass counted as a crossing | Rules decide; usually take the first flying lap |
| `opencv:FAIL` on .ts | No FFmpeg in pip OpenCV on macOS | Lossless remux to .mp4 (new folder) |
| OSD timer visible but "no OSD timer found" | HDZero font / wide spacing / timer partly in the side bar | Motion arming is used; rely on `context` for crashes |

The audit never edits fpvlaps or its config file: use `--lap-range` / `--set` per run.

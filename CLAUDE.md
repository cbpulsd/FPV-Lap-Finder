# Instructions for Claude (and other coding agents)

This repo finds an FPV pilot's fastest 3 consecutive clean laps in their DVR recordings and exports
each result as an .mp4 clip with a lap-time overlay. Most people arrive here with the short prompt from
the top of [README.md](README.md):

```text
Find my 3 best 3-lap runs with Racegow.
Repo: <GitHub link or local folder>
Footage folder: <folder>
Track: <e.g. RaceGOW 6 Track 4, or the track's name>
Good lap: <file name> starting at <time, e.g. 1:05.8 or 65.8, or "not sure">
Overlay colour (optional): <yellow (default), or e.g. light blue or #0196D1>
```

## Scope: only the best-laps job

This repo has other tools (leaderboard lookup, YouTube upload, freestyle highlights, sector splits,
history, lap comparison, YouTube `verify`, track folder READMEs and saved track profiles). They're
**shelved**: don't read their docs, run them, offer them or ask about them unless the pilot asks for
that tool by name or task. A best-laps job uses only `fpvlaps.py` (doctor, extract, analyze, course,
render) and `fpvaudit.py`.

The only inputs you ask the pilot for are the **footage folder**, the **track** and a **good lap**, plus
the **overlay colour** (optional, never blocking). Ask for whatever is missing in one message. A pilot who has no good lap to hand can pick the start gate from
pictures instead (step 3). Other questions: only those under **When to stop and ask**.
**Never ask the pilot to create, download or edit a file** (a JSON, a README, a track profile, a
config): anything the tool needs, you make or fetch, or you go on without it.

The first line carries two numbers: **how many runs** (clips) and **laps per run**. "Find my 5 best
5-lap runs" means five clips of five back-to-back laps each; "best 5 (not 3)" alone means five clips
of the usual 3 laps. If the pilot asks for runs of more (or fewer) than 3 laps anywhere in the prompt
("5-lap runs", "5 consecutive laps", "Laps per run: 5"), scale the whole job to that number N: see
**Laps per run** below.

When you get that prompt (or anything like it), follow **Run a best-laps job** below from start to
finish. Do the work yourself. Stop and ask the pilot only for the reasons listed under **When to stop
and ask**.

## Run a best-laps job

### What the pilot gives you, and the defaults for everything else

| Input | If not given |
|---|---|
| Repo (link or folder) | You're already in it (this file is at its root) |
| Footage folder | **Ask**: required |
| Track | Read it from the folder name if it's there (e.g. `RACEGOW6-TRACK4` = RaceGOW 6 Track 4). Otherwise **ask** once, with any other missing input; "don't know" or a non-RaceGOW track is a fine answer, and you go on without the layout |
| Files to scan | All videos in the footage folder |
| Good lap: file + start time | **Ask**, with any other missing input. If the pilot isn't sure, let them pick the start gate from pictures (step 3). Never choose the gate yourself |
| Track name for the overlay | The track (e.g. `RaceGOW 6 Track 4`), else the footage folder's name; ASCII only |
| Track layout | If the track is a RaceGOW track with a number, or the pilot gives a GeddyV track-visualizer link: `--track-data racegow:N` (see **Track layout** below). Otherwise none. It's downloaded by the tool; if that fails, go on without it |
| Overlay colour | Yellow (`#FFD21F`). If `fpvlaps.local.json` at the repo root sets `OVERLAY_ACCENT`, that's this machine's colour: use it and don't ask. Otherwise **ask** in your first message to the pilot (with any missing input, or as you start step 2), but don't wait for the answer: no answer by step 7 means yellow. Turn a colour name into a hex code (e.g. light blue `#4FC3F7`) and say which you used |
| Laps per run (N) | 3, the RaceGOW result. Any other number the pilot asks for: `--laps N` in step 5 |
| Clips | Ranks 1, 2 and 3 (the tool ranks at most 5); 10 s before and 10 s after the laps; overlay at 0.7 size; native resolution (`--upscale 4k` only if asked) |
| Where clips go | A new folder next to the footage: `<footage folder>-clips`. **Never** inside the footage folder |

If the repo is a link and you're not inside it, clone it into a folder whose path has no spaces (e.g.
`C:\Racegow` or `~/Racegow`), work from there, and keep following this file.

### Rules

- **Never modify, move or delete the pilot's original files.** Everything you make goes in new folders.
- **Don't edit the code or `config.py`.** Per-run settings go in `--lap-range` and `--set NAME=VALUE`.
- **You must look at the images** (frame sheets) to place the anchor and to audit. If you can't view
  images, stop and say so.
- Paths below use `<py>` for the repo's venv Python:
  - **Windows:** `.\.fpvlaps-venv\Scripts\python.exe`. Use PowerShell, and run
    `$env:PYTHONUTF8 = "1"` in every shell before Python.
  - **macOS/Linux:** `.fpvlaps-venv/bin/python`.
- `<fpv>` = `skills/fpv-best-laps/scripts/fpvlaps.py`, `<audit>` = `skills/fpv-laps-audit/scripts/fpvaudit.py`.
- Read [`skills/fpv-best-laps/SKILL.md`](skills/fpv-best-laps/SKILL.md) and
  [`skills/fpv-laps-audit/SKILL.md`](skills/fpv-laps-audit/SKILL.md) before step 3. They have the
  details and the known problems with their fixes. Where they differ from this file, this file wins.
  Skip their parts on track READMEs, `track.json` / `save-track`, sectors, history, `compare` and
  `verify`, which are shelved.
- Run long steps (conversion, extraction, rendering) in the background, and tell the pilot roughly how
  long they take. The first decode takes about 15 min per 30-40 min of 720p footage. Re-runs reuse it.
- Keep the pilot posted at each step in a sentence or two.

### Steps

1. **Set up** (skip parts already done):
   - Python 3.9+ must exist; if it doesn't, ask the pilot to install it (Windows:
     `winget install Python.Python.3.12`, macOS: python.org or `brew install python`).
   - Create the venv: `py -3 -m venv .fpvlaps-venv` (Windows) or `python3 -m venv .fpvlaps-venv`.
   - Install with `<py> -m pip install -r skills/fpv-best-laps/scripts/requirements.txt`.
   - Run `<py> <fpv> doctor` and note which renderer it reports.

2. **Make the batch folder** (copies only):
   - **`.ts` footage:** run `<py> <audit> remux "<footage>" "<footage>-mp4"`. It's a lossless copy, and
     every file must print `OK` (same frame count). If only some files were asked for, move the other
     remuxed copies into `<footage>-mp4/not-scanned/`. The tool doesn't look in subfolders.
   - **`.mp4`/`.mov` footage:** if all files are scanned, use the footage folder as is; it's only read.
     For a subset, make `<footage>-scan` and hard-link the chosen files into it, or copy them if they're
     on another drive.
   - Run `<py> <audit> probe "<batch>"` and look at its sheet (`fpvlaps-work/<batch>/sheets/probe.jpg`).
     Check for:
     - files that can't be decoded;
     - duplicate exports of the same flight (keep one);
     - more than one quad (different OSD name or camera look): **ask**.

3. **Pin the anchor**, a frame where a lap starts with a **flying** pass through the start/finish gate.
   - **With a good lap from the pilot:**
     - Run `<py> <audit> sheet "<batch>/<file>.mp4" --from <time-1.5> --to <time+1.5> --step 6`, then
       again with `--step 1` around the gate pass.
     - Pick the frame of the flying pass through the start/finish gate.
     - **Check what follows the time.** Sheet the next N laps at about 1 frame/s. Pilots remember
       "the good laps" loosely: on Track 5 the given time was the first pass after a relaunch, and a crash
       came 3 s later; the clean laps were in the next flight of that video. If a crash or STATS screen
       follows within the laps, the pass still shows which gate is start/finish, but look for the flight
       that holds the clean laps (step 4's `period` marks every crash), use that flight's pass, and tell the
       pilot what you found.
     - **Don't anchor on the first pass after a takeoff or relaunch** (pad launch or a re-arm after a crash).
       Laps right after a launch are often flown differently: on Track 5 the post-launch lap was 0.4-0.8 s
       shorter, and as the reference it made every other lap fail. Use the same gate one lap later.
   - **Without one, the pilot picks the start gate from pictures.** Do step 4's `extract` and `period`
     first: they need no anchor and give the lap length. Use a steady flight with several laps.
     - Sheet one whole lap from the middle of that flight, plus about a second, with large pictures:
       `--step 12 --cols 5 --width 380`. Each picture is labelled with its frame number and time.
     - Send the pilot the sheet and **ask** which picture is closest to passing the start/finish gate.
       With the track layout, `course` (see **Track layout**) may help you describe the order of the
       gates. It can't tell you which gate in the pictures is gate 1.
     - Then sheet every frame around their pick, as with a good lap, and look one lap length earlier
       and later: the same gate must come back. If it doesn't, ask again.
     - In the report, say the start gate was picked from pictures.
   - **Don't choose the gate yourself, with or without the layout.** The gates are look-alike pipes, and
     the first gate after takeoff isn't always the start gate: pilots may launch facing elsewhere and
     pass other gates first. A wrong gate still gives neat, repeatable and wrong lap times.
   - **Wait for the pilot's answer** before step 5. Remuxing and extraction can run meanwhile.
   - Either way, write down the crossing in words (e.g. "first frame after the gate's left leg leaves the
     picture") and its frame number. A given time may be a few frames off after conversion; trust the
     picture. The anchor video and frame are the `<file>:<frame>` used in steps 5 and 6.

4. **Lap length**:
   - Run `<py> <fpv> extract --videos "<batch>"`.
   - Make a `sheet` of the anchor video's flight (the good-lap video, or the flight used for the
     pictures in step 3) at about 1 frame per second (`--step 60` at 60 fps).
   - Run `<py> <audit> period "<work>"`. The work folder is `fpvlaps-work/<batch folder name>`.
   - `period` marks each crash: "OSD timer hidden (STATS screen...)". Each flight between them starts
     with a relaunch lap. Crashes are common (Track 5: four in one 98-second recording). Use them to pick a
     steady flight, and to check the good-lap time in step 3. Without an OSD timer it can't mark them:
     look for STATS screens in the overview sheet.
   - Decide the real lap length from the overview. If the detected period is about 2x or 0.5x of it,
     add `--lap-range LO-HI` around the real lap in step 5.

5. **Analyse**: run `<py> <fpv> analyze --videos "<batch>" --anchor <file>:<frame> --no-readme`, adding
   `--lap-range` if needed, `--laps N` when the pilot asked for N-lap runs (N ≠ 3), and
   `--track-data racegow:N` when the track layout is known.
   - If two gates are passed within about 0.5 s of each other, add `--set REFINE_SEARCH=20`.
   - If few laps come out clean and `laps.csv` rejects most of them only for a cost just over 0.38,
     re-run with `--set CLEAN_COST_MAX=0.45`. Say so in the report; the audit decides. Every `--set` is
     recorded in `report.md` and `result.json`, and laps that are clean only because of it are listed
     as close calls.
   - If `report.md` warns that the reference lap looks wrong, check first whether the anchor is the
     first pass after a takeoff or relaunch (step 3), and move it one lap later.

6. **Audit ranks 1, 2 and 3** with `skills/fpv-laps-audit/SKILL.md` section 4:
   - **Crossings:** look at `sheets/rankN_crossings.jpg`. Every row must show the same event at the
     same gate.
   - **Context:** run `<py> <audit> context "<work>" --rank N`. There must be no crash at any
     crossing, and the first crossing isn't the pad launch unless that lap counts.
   - **Recount:** run `<py> <audit> recount "<work>" --rank N --template <file>:<frame>`. It must
     say AGREE.
   - If a rank fails, fix the cause and re-run, or move on to rank 4, 5... so the pilot still gets
     **3 clips that pass**. Say which ranks you skipped and why.
   - A recount that disagrees only because a crossing is a few frames off is fixable. Run
     `<py> <audit> crossings "<work>" --rank N`: every frame around **all** crossings (N + 1 of them:
     four for 3 laps), large. Pick the same event in each and render that rank with
     `--crossings F0,F1,...` (N + 1 frames). Re-run `crossings` with `--frames F0,F1,...` to check your
     picks. Use one event for all of them; mixing your frames with the tool's gives wrong times. When the
     gate isn't seen head-on in one block (an angled or low pass), use an event every block shares, e.g.
     "first frame after the bottom bar leaves the picture". Report the corrected times and that they
     were set by hand. A recount "weak match" at a crossing is the recount's problem, not proof of a
     wrong crossing: the frames decide.
   - **Close calls.** Read the "Close calls" table in `report.md`. It lists laps that are clean only just,
     only with a relaxed setting, or much faster than the rest. Also treat these as close calls:
     - an unusual gate pass (low or angled, a bar filling the picture, a wobble right after);
     - a lap whose `coursecheck` row drifts from the pilot's other laps;
     - a hand crossing more than ~3 frames from the tool's.

     Look at each one's frames. A close call stays in a result only if the frames show it clean or the
     pilot confirms it. Show the pilot the frames and ask. If they confirm, keep the flag: render with
     `--note "lap K clean on the pilot's word"` and say so in the report. A rejected lap the pilot says
     is clean: re-run `analyze` with the setting that rejected it relaxed (`--set`), for that job only.
   - The tool keeps at most 5 ranks. If fewer than the pilot asked for pass, say so rather than
     padding with failed ranks, unless the pilot says to render them anyway.

7. **Render each passing rank** with
   `<py> <fpv> render --work "<work>" --rank N --lead 10 --tail 10 --overlay-scale 0.7 --title "<track name> - {total}" --save-to "<footage>-clips"`.
   - Add `--accent <hex>` when the pilot chose an overlay colour. Without it the overlay is yellow, or
     this machine's colour from `fpvlaps.local.json`.
   - Add `--upscale 4k` only if asked.
   - Then run `<py> <audit> clipcheck "<work>" --rank N`. It must say IN SYNC, and the overlay in
     `sheets/rankN_lastframe.jpg` must match `report.md`.

8. **Report**:
   - For each clip: the video, lap 1/2/3 times, total, start time in the source, and the clip's full path.
   - Runners-up, and why any rank was skipped.
   - **Close calls**, in their own section: each lap, why it's close, the frames, and whether the frames
     settled it or the pilot confirmed it ("clean on the pilot's word"). Mark them in the results table too.
   - Which renderer was used, and the overlay colour.
   - The fpv-laps-audit verification table, including what was **not** verified: the gates against
     the organiser's flythrough, and official timing.
   - Then offer what's next: other ranks, a different clip length, 4K, or deleting the `-mp4` copies
     once the pilot is happy.

### Track layout

RaceGOW tracks are published as 3D layouts by the GeddyV track visualizer
(`https://racegow.geddyv.lt/track-visualizer/<N>/`). `--track-data racegow:N` reads the layout and works
out the course: gate order, where each gate falls in the lap, which gate is the start/finish (gate 1),
and which openings sit close to it. Use it whenever the track number is known:

- Before step 3: `<py> <fpv> course --track-data racegow:N --lap-s <rough lap>` prints the course. Use
  it to recognise the start gate in the footage and to know which gates come right before and after it
  (look-alikes there are the usual cause of crossings on the wrong gate).
- Step 5: `--track-data racegow:N` on `analyze` adds the course to `report.md` and limits the crossing
  search so it can't reach the openings next to the start gate (no hand-tuned `REFINE_SEARCH` needed).
- Step 6, in addition: `<audit> coursecheck "<work>" --rank N` shows every lap at each gate's predicted
  moment. Every column should show the same gate in every row; a different view in one row is a skipped
  or re-flown gate. The moments are approximate (a few % of a lap): judge "about to pass / passing".
  With many openings (Track 5: 13) the tiles get small; add `--width 300`.
- **The layout can't find the start gate on its own.** It's pipes only, with no room landmarks, and
  several openings are often the same size and height (Track 5: six identical low squares). Tested on
  Track 5, a layout-only run found the right gate but couldn't prove it, and anchored on a bad lap. Use
  the layout to describe the start gate to the pilot, e.g. "the low square in the front face, entered
  straight on, ~0.75 s before the tall opening round the end of the left wall". Then let them confirm it
  (step 3).
- The pilot's good-lap time is still the best anchor. With the layout it only needs to be rough.
- Once the start gate is confirmed, save the anchor's frame sheet next to the clips as
  `start-gate.jpg`. On a later batch from the same track, show it to the pilot: "is this your start
  gate?" is quicker for them than finding a new good-lap time.
- The tool downloads the layout itself. If the download fails (no network, the site is down),
  `analyze` says so and carries on without it. Do the job without the layout and say so in the report.
  Never ask the pilot to download or make the layout file.
- Credit GeddyV's visualizer when you use its data, and don't copy the layout files into this repo.

### Laps per run

When the pilot asks for runs of N laps (e.g. "my 3 best 5-lap runs"), everything scales to N:

- `analyze --laps N` ranks the fastest windows of N back-to-back clean laps (up to 5 ranks).
  `report.md` says "best N consecutive laps", and each crossings sheet has N + 1 rows.
- Audit every one of the N + 1 crossings per rank, exactly as for 3 laps: same gate in every row, no
  crash at any crossing, `recount` must AGREE. A longer run has more places for a crash or a missed
  gate to hide.
- Render the same way. The overlay reads "BEST N CONSECUTIVE LAPS" and lists all N laps, and the clip
  is `bestN_laps_<video>_<total>s.mp4`. `--crossings` takes N + 1 frames.
- If no video has N clean laps in a row, `report.md` says so. Its "Every clean run" table shows the
  longest runs there are: tell the pilot, and offer those (or fewer laps) instead of guessing.
- The RaceGOW leaderboard and `verify` stay 3-lap. Say that an N-lap total isn't a RaceGOW result.

### Timing every lap of a stretch

When the pilot wants every lap timed ("all the laps in hdz_199 after 50 s"), not just the best 3: after
step 5, find the stretch in the "Every clean run" table of `report.md`, audit it with
`<audit> context|recount "<work>" --run <file>@<seconds>`, render it with
`<fpv> render --work "<work>" --run <file>@<seconds> ...` (same options as step 7), then
`<audit> clipcheck "<work>" --run <file>@<seconds>`. Report every lap time, the total and where the run
stopped (and why: a rejected lap, a crash, the end of the flight).

### When to stop and ask

- Python or another tool can't be installed (a download keeps failing, admin rights needed).
- The footage folder is missing.
- The track isn't in the prompt or the folder name (ask once; "don't know" is a fine answer).
- No good lap was given, or its time doesn't show a gate pass: ask for one, or have the pilot pick the
  start gate from pictures (step 3).
- More than one quad is in the folder, or it's unclear which gate is start/finish.
- The pad-launch lap would change the result, so the race rules decide.
- No rank passes the audit even after the fixes above.

## Shelved tools

[README.md](README.md) also lists the leaderboard position, YouTube upload and freestyle highlights
skills, and `fpvlaps.py` has sector splits, history, lap comparison, `verify`, track READMEs and
`save-track`. They're shelved (see **Scope** above). Use one only when the pilot asks for it, and then
follow its `SKILL.md`.

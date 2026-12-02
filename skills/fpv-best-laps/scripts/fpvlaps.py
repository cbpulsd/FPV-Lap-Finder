#!/usr/bin/env python3
"""fpv-best-laps: find the fastest 3 consecutive clean laps in a folder of FPV recordings and export
the clip with a left-aligned lap-time overlay.

  python fpvlaps.py doctor
  python fpvlaps.py run      --videos DIR [--work DIR] [--track PROFILE.json] [--anchor VIDEO:FRAME]
                             [--readme FILE | --no-readme] [--sectors 3 | --sectors F1,F2,...]
  python fpvlaps.py extract  --videos DIR [--work DIR]
  python fpvlaps.py analyze  --videos DIR [--work DIR] [--track PROFILE.json] [--anchor VIDEO:FRAME]
                             [--reference-video VIDEO] [--readme FILE | --no-readme]
  python fpvlaps.py verify   (--url YOUTUBE_URL | --videos DIR) [--claim 30.82 | --claim 10.27,10.33,10.22]
                             [--start h:mm:ss] [--end h:mm:ss] [--tolerance 0.05] [--track PROFILE.json]
  python fpvlaps.py save-track --work DIR [--to TRACK_DIR] [--force]
  python fpvlaps.py history  --track TRACK_DIR|NAME [--work-root DIR] [--out DIR]
  python fpvlaps.py compare  [--work DIR] [--lap [SESSION/]VIDEO:N|VIDEO@SECONDS|VIDEO:best --lap ...]
                             [--work-root DIR] [--renderer ...] [--audio a|b|none] [--no-video]
  python fpvlaps.py render   --work DIR [--rank 1] [--renderer auto|hyperframes|opencv]
                             [--background blur|black] [--blur-strength 40]
                             [--music FILE|auto] [--music-volume -10] [--save-to DIR]
                             [--lead 1] [--tail S] [--title "... {total}"] [--overlay-scale 0.7] [--upscale 4k]
  python fpvlaps.py save     --work DIR --save-to DIR [--rank N]   (copy already-rendered clips)

`run` = extract + analyze + render. Everything is cached under the work directory, so re-running
`analyze` after a `--anchor` correction takes seconds.

Tuning (any command): `--lap-range 3-15` limits the lap periods considered (seconds; use it when the
detected lap period is 2x or 0.5x the real lap); `--set NAME=VALUE` overrides any constant in
fpvlaps/config.py for this run (e.g. `--set REFINE_SEARCH=20`), without editing the file.

Track folder README: when --videos is a batch folder (e.g. Track2/2nd), README.md in that folder or
its parent is read. The reference lap is, in order: --track / --anchor / --reference-video, track.json
next to the README, the README's **Correct lap:** line, automatic calibration. --reference-video (or a
**Correct lap:** line with only a video) names a video holding at least one correct lap: calibration
then takes its reference lap from that video only. After verifying a run, `save-track` copies
its profile next to the README for later batches. See fpvlaps/trackdir.py for the README format.

YouTube (optional, needs yt-dlp): `--url` replaces `--videos` on run/extract/analyze/verify. The video is
downloaded to <work>/source/ (default work ./fpvlaps-work/yt_<id>) and analysed as a one-video batch.
`verify` = extract + analyze + check a claimed result (`--claim`), written to <work>/verify.md. Only
analyse videos you own or have permission to use.

`history` charts best lap, best 3, median clean lap and clean-lap % over every analysed session of a
track (the result.json files under --work-root) into history.html; see fpvlaps/history.py.

`compare` renders two laps side by side with both lap clocks and the running gap (DTW alignment), plus
sector deltas, into <work>/compare/. No --lap: this session's best lap vs the best lap on the track.
See fpvlaps/compare.py."""
import argparse
import os
import sys
from pathlib import Path

# Single-threaded BLAS, set before numpy loads. Extraction forks a Pool after numpy is imported, and a
# forked OpenBLAS thread pool spins forever in osd.classify's matrix product (seen 2026-11-01: 7
# workers at 300% CPU for 35 min, no video finished). The code is vectorised per frame, so one BLAS
# thread costs nothing measurable.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

sys.path.insert(0, str(Path(__file__).resolve().parent))


def default_work(videos):
    return Path.cwd() / "fpvlaps-work" / Path(videos).resolve().name


LOCAL_CONFIG = Path(__file__).resolve().parents[3] / "fpvlaps.local.json"


def apply_local_config(cfg, path=LOCAL_CONFIG):
    """This machine's defaults: fpvlaps.local.json at the repo root, {"NAME": value} for constants in
    fpvlaps/config.py (e.g. {"OVERLAY_ACCENT": "#0196D1"}). Not in git; --set and --accent still win."""
    import json
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"{path}: not valid JSON ({e})")
    done = {}
    for name, val in data.items():
        if not name.isupper() or not hasattr(cfg, name):
            raise SystemExit(f"{path}: {name} is not a constant in fpvlaps/config.py")
        done[name] = dict(default=getattr(cfg, name), value=val, source=path.name)
        setattr(cfg, name, val)
        print(f"  local config ({path.name}): {name} = {val!r}")
    return done


def apply_overrides(ap, a):
    """fpvlaps.local.json, then --lap-range / --set: patch fpvlaps.config before the pipeline modules
    import their constants."""
    import ast
    import fpvlaps.config as cfg
    local = apply_local_config(cfg)
    sets = list(a.set)
    if a.lap_range:
        try:
            lo, hi = (float(x) for x in a.lap_range.split("-"))
        except ValueError:
            ap.error("--lap-range wants LO-HI in seconds, e.g. 3-15")
        sets.append(f"PERIOD_RANGE_S=({lo}, {hi})")
    # recorded in result.json, so a relaxed setting stays visible (the overlay colour doesn't touch timing)
    cfg._overrides = {k: v for k, v in local.items() if k != "OVERLAY_ACCENT"}
    for kv in sets:
        name, _, val = kv.partition("=")
        if not hasattr(cfg, name) or not name.isupper():
            ap.error(f"--set: {name} is not a constant in fpvlaps/config.py")
        default = cfg._overrides.get(name, {}).get("default", getattr(cfg, name))
        try:
            setattr(cfg, name, ast.literal_eval(val))
        except (ValueError, SyntaxError):
            ap.error(f"--set {name}: {val!r} is not a Python literal")
        cfg._overrides[name] = dict(default=default, value=getattr(cfg, name))
        print(f"  config: {name} = {getattr(cfg, name)!r} (default {default!r})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["doctor", "run", "extract", "analyze", "render", "save-track", "verify", "history",
                                        "compare", "save", "course"])
    ap.add_argument("--videos", help="folder of FPV recordings (one session per file)")
    ap.add_argument("--url", help="YouTube video to analyse instead of --videos (downloaded with yt-dlp)")
    ap.add_argument("--start", help="with --url: analyse from this time in the video (h:mm:ss, m:ss or seconds)")
    ap.add_argument("--end", help="with --url: analyse up to this time in the video")
    ap.add_argument("--claim", help="claimed result to verify: a 3-lap total (30.82) or the lap times "
                                    "(10.27,10.33,10.22); implies the verify step")
    ap.add_argument("--tolerance", type=float, help="verify: allowed difference per lap in seconds "
                                                    "(default 3 frames: 0.05 s at 60 fps, 0.10 s at 30 fps)")
    ap.add_argument("--work", help="cache/output folder (default ./fpvlaps-work/<videos folder name>)")
    ap.add_argument("--track", help="track profile JSON to reuse (skips gate calibration); "
                                    "history: the track folder or its name (e.g. Track2)")
    ap.add_argument("--work-root", default="fpvlaps-work",
                    help="history/compare: folder holding one work directory per session (default ./fpvlaps-work)")
    ap.add_argument("--out", help="history: folder for history.html (default: the track folder)")
    ap.add_argument("--sectors", help="sector splits: a count (split the reference lap evenly, default 3) or "
                                      "reference-lap frames F1,F2,... (saved in track.json)")
    ap.add_argument("--lap", action="append", help="compare: a lap as [SESSION/]VIDEO:N (Nth lap in laps.csv), "
                                                   "VIDEO@SECONDS or VIDEO:best; give two (default: this session's "
                                                   "best lap vs the best lap on the track)")
    ap.add_argument("--audio", default="a", choices=["a", "b", "none"],
                    help="compare: audio of lap A (default), lap B, or none")
    ap.add_argument("--no-video", action="store_true", help="compare: only compare.md/json and gap.png")
    ap.add_argument("--anchor", help="manual start-gate crossing VIDEO:FRAME (overrides auto calibration), or "
                    "VIDEO:START-END for both crossings of one correct lap")
    ap.add_argument("--reference-video", help="a video (name in --videos, or a path) that holds at least one "
                    "correct lap: calibrate on its laps only (no frame needed, unlike --anchor)")
    ap.add_argument("--readme", help="track README to use (default: README.md in --videos or its parent)")
    ap.add_argument("--no-readme", action="store_true", help="ignore the track README")
    ap.add_argument("--to", help="save-track: folder to save track.json/.npz in (default: the track README's folder)")
    ap.add_argument("--force", action="store_true", help="save-track: replace an existing track.json (kept as .bak)")
    ap.add_argument("--workers", type=int, help="parallel videos during extraction")
    ap.add_argument("--rank", type=int, default=1, help="which result to render (1 = fastest)")
    ap.add_argument("--renderer", default="auto", choices=["auto", "hyperframes", "opencv"])
    ap.add_argument("--lead", type=float, default=1.0, help="seconds of footage before/after the 3 laps "
                                                                     "(compare: before/after the laps)")
    ap.add_argument("--tail", type=float, help="render: seconds of footage after the 3 laps (default: same as --lead)")
    ap.add_argument("--background", default="blur", choices=["blur", "black"],
                    help="fill the black side bars with a blurred copy of the footage (default) or keep them")
    ap.add_argument("--blur-strength", type=float, default=40, help="background blur radius in pixels (default 40)")
    ap.add_argument("--music", help="mix music under the clip: an audio file, or 'auto' for a generated track "
                                    "(default: no music, original audio only)")
    ap.add_argument("--music-volume", type=float, default=-10.0,
                    help="with --music: music level relative to the motor audio, in dB (default -10)")
    ap.add_argument("--title", help="overlay subtitle (default: '<videos folder> · <video>'); {total} is replaced "
                                    "by the 3-lap total, e.g. 'RaceGOW6 Track 2 - {total}'")
    ap.add_argument("--overlay-scale", type=float, default=1.0,
                    help="render: size of the lap-time panel relative to the default (OpenCV renderer), e.g. 0.7")
    ap.add_argument("--upscale", help="render: also re-encode the clip at this size, e.g. 4k, 1440p or 3840x2160 "
                                      "(same frames; for YouTube's higher-bitrate 4K encode)")
    ap.add_argument("--track-data", help="analyze/run/course: the track's 3D layout, racegow:N (GeddyV track "
                                         "visualizer), its URL or a saved .json: gate order and timing in the "
                                         "report, crossing search kept short of gates next to the start gate")
    ap.add_argument("--lap-s", type=float, help="course: lap time in seconds, to show each gate in seconds")
    ap.add_argument("--laps", type=int, default=3, help="analyze/run: laps in each ranked result, e.g. 5 for the "
                                                         "fastest 5 back-to-back clean laps (default 3, the RaceGOW result)")
    ap.add_argument("--run", help="render: instead of a ranked best-3 window, every back-to-back clean lap in one video "
                                  "from the first lap after a time, e.g. hdz_199@50 or hdz_199@0:50.7 (see report.md "
                                  "'Every clean run')")
    ap.add_argument("--max-laps", type=int, help="render --run: stop after this many laps (default: the whole run)")
    ap.add_argument("--crossings", help="render: hand-checked gate-crossing frames for --rank, e.g. 1328,1720,2117,2535 "
                                        "(start of lap 1, then each lap's end); lap times and total come from them")
    ap.add_argument("--accent", help="render: overlay accent colour as hex, e.g. #0196D1 (default: OVERLAY_ACCENT "
                                     "in config.py, #FFD21F yellow, or this machine's fpvlaps.local.json)")
    ap.add_argument("--note", help="render: a note kept with the clip in export/render_<tag>.json, e.g. "
                                   "'lap 3 clean on the pilot's word' for a close call")
    ap.add_argument("--save-to", help="render/run/save: also copy the finished clip here (e.g. on Windows). Must be "
                                      "outside the recordings folder, which is deleted after publishing")
    ap.add_argument("--lap-range", help="lap periods to consider, in seconds, e.g. 3-15 (default 3-30): "
                                        "PERIOD_RANGE_S for this run")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="override a constant in fpvlaps/config.py for this run, e.g. REFINE_SEARCH=20 (repeatable). "
                         "Applies to analysis and rendering; the parallel extraction workers start fresh and "
                         "keep config.py's values")
    a = ap.parse_args()
    apply_overrides(ap, a)

    if a.command == "doctor":
        from fpvlaps.doctor import doctor
        sys.exit(doctor())

    if a.command == "save-track":
        from fpvlaps.trackdir import save_track
        if not a.work:
            ap.error("--work is required")
        save_track(a.work, a.to, a.force)
        return

    if a.command == "history":
        from fpvlaps.history import write_history
        if not a.track:
            ap.error("--track is required (track folder or name)")
        write_history(a.track, a.work_root, a.out)
        return

    if a.command == "save":
        from fpvlaps.render import save_copies
        if not (a.work and a.save_to):
            ap.error("--work and --save-to are required")
        save_copies(a.work, a.save_to, a.rank if "--rank" in sys.argv else None)
        return

    if a.command == "course":
        from fpvlaps import course as course_mod
        if not a.track_data:
            ap.error("--track-data is required, e.g. racegow:4")
        cache = Path(a.to) / "track-data.json" if a.to else None
        T = course_mod.load(a.track_data, cache=cache)
        seq = course_mod.sequence(T["configuration"])
        text = "\n".join(course_mod.lines(seq, a.lap_s, course_mod.source_url(a.track_data) or a.track_data))
        print(text)
        if a.to:
            (Path(a.to) / "course.md").write_text(f"# {T.get('name', 'Course')}\n\n" + text + "\n", encoding="utf-8")
            print(f"  wrote {Path(a.to) / 'course.md'} and {cache}")
        return

    if a.command == "compare":
        from fpvlaps.compare import compare
        compare(a.work, a.lap, a.work_root, a.renderer, a.audio, a.lead, not a.no_video)
        return

    needs_input = a.command in ("run", "extract", "analyze", "verify")
    if needs_input and bool(a.videos) == bool(a.url):
        ap.error("give either --videos or --url")
    if (a.start or a.end) and not a.url:
        ap.error("--start/--end need --url (cut local recordings yourself)")
    if a.url:
        from fpvlaps.youtube import default_work as yt_work
        work = Path(a.work) if a.work else yt_work(a.url)
    else:
        work = Path(a.work) if a.work else default_work(a.videos or ".")
    work.mkdir(parents=True, exist_ok=True)

    if a.url and needs_input:
        from fpvlaps.youtube import prepare
        print(f"[0/3] downloading {a.url} -> {work / 'source'}")
        print("  only analyse videos you own or have permission to use (YouTube terms of service)")
        a.videos = str(prepare(a.url, work, a.start, a.end)[0])
    if needs_input:
        from fpvlaps.media import list_videos
        from fpvlaps.extract import extract_all
        videos = list_videos(a.videos)
        print(f"[1/3] extracting features from {len(videos)} video(s) -> {work}")
        names = extract_all(videos, work, a.workers)
        if not names:
            sys.exit("No readable videos")
    if a.command in ("run", "analyze", "verify"):
        from fpvlaps.analyze import analyze
        from fpvlaps.trackdir import choose_reference
        print("[2/3] calibrating track + detecting laps")
        ch = choose_reference(a.videos, a.track, a.anchor, a.readme, not a.no_readme, a.reference_video)
        if ch["readme"]:
            print(f"  track README: {ch['readme']}")
        if a.reference_video and not a.url:
            if ch["readme"]:
                from fpvlaps.trackdir import record_reference_video
                record_reference_video(ch["readme"], ch["reference_video"]["path"])
            elif not a.no_readme:
                print("  no track README: create one in the track folder from assets/track-README-template.md "
                      "(demo link, flythrough start, **Correct lap:** with this reference video)")
        print(f"  reference: {ch['how']}")
        try:
            analyze(work, names, track=ch["track"], anchor=ch["anchor"], videos_dir=a.videos,
                    correct_lap=ch["correct_lap"], readme=ch, sectors=a.sectors,
                    reference_video=ch["reference_video"], laps_per_result=a.laps, track_data=a.track_data)
        except RuntimeError as e:
            if a.command != "verify":
                # a plain message, not a traceback: this is the footage, not a bug
                sys.exit(f"\nanalyze stopped: {e}\nThe tool couldn't find the start gate on its own. Give it one "
                         "with --anchor VIDEO:FRAME: a frame where a flying lap starts at the start/finish gate "
                         "(from the pilot's good lap, or the start gate the pilot picked from pictures).")
            from fpvlaps.verify import cannot_time
            cannot_time(work, a.claim, e)
            sys.exit(1)
    if a.command == "verify" or (a.claim and a.command in ("run", "analyze")):
        from fpvlaps.verify import verify
        print("[verify] checking the claim" if a.claim else "[verify] no --claim: reporting the best clean laps")
        verify(work, a.claim, a.tolerance)
    if a.command in ("run", "render"):
        from fpvlaps.render import render
        print("[3/3] rendering")
        render(work, rank=a.rank, renderer=a.renderer, lead=a.lead, title=a.title,
               background=a.background, blur_strength=a.blur_strength, music=a.music,
               music_volume=a.music_volume, save_to=a.save_to, tail=a.tail, overlay_scale=a.overlay_scale,
               upscale=a.upscale, crossings=a.crossings, run=a.run, max_laps=a.max_laps, note=a.note,
               accent=a.accent)


if __name__ == "__main__":
    main()

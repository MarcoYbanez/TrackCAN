# Video overlay (TCAN-53)

`scripts/video_overlay.py` draws the DataLogger's data over on-board track video.

![Preview: synthetic data over a plain generated background](images/video-overlay-preview.png)

Everything above is **synthetic** (`scripts/make_overlay_demo.py`). No real log or video has been through the tool.

## Setup

Needs ffmpeg and ffprobe (tested with 9.0.2), Python 3.12 and Pillow 10.1 or newer (tested with 13.0.0). Text uses the font inside Pillow (Aileron, CC0); no font or image files are added to the repo.

    python3 -m venv .venv && .venv/bin/pip install "Pillow>=10.1"

## Use

Use the **high-res** log of the session (`Mnnnnnnn`). Daily logs hold GPS at 1 Hz, so the overlay would blank between fixes.

    # 1. find the clock offset with single frames (pick a video time where something obvious happens)
    python scripts/video_overlay.py ride.mp4 LOG0001.CSV -o check.png --still 95 --offset 2.5 --line LAT1,LON1,LAT2,LON2
    # 2. short test clip, then the whole file
    python scripts/video_overlay.py ride.mp4 LOG0001.CSV -o test.mp4 --from 90 --duration 20 --offset 2.5 --line ...
    python scripts/video_overlay.py ride.mp4 LOG0001.CSV LOG0002.CSV -o out.mp4 --offset 2.5 --line ...

`--line` is the start/finish segment as in `docs/track-analysis.md` (add `--reverse` if the direction is wrong). Without it there are no lap times. Lap detection and validity come from `track_analysis.py`; the log is read through `export_gpsimu_log.py`. `scripts/check_datalogger_log.py LOG` checks a log first.

Other options: `--mph`, `--redline RPM` (none by default), `--hide laps,map,g,speed,rpm,...`, `--max-gap S`, `--fps` (overlay update rate, 15), `--encoder h264_videotoolbox`.

## Time sync

The log carries GPS UTC. The video's UTC start is the file's `creation_time` **plus `--offset` seconds**.

* Positive offset: the camera clock is behind. A later offset makes the overlay run ahead.
* Many cameras write local time into `creation_time` while labelling it UTC; then the offset includes the time zone (for example `--offset 14400`). `--start-utc` replaces `creation_time` altogether.
* The tool prints both time ranges and refuses when they do not overlap. An overlap does not prove the offset is right: check it with `--still` (car starting to move is easy to see).
* Cameras that split a recording into chapters may give each file the same `creation_time`: add the earlier chapters' durations to `--offset`. **[unverified]** for any particular camera.

## What is shown, and where it comes from

| Element | Source | Hidden when |
|---|---|---|
| Track map, position dot, start/finish | GNSS records (map is the best clean lap, north up) | no fix in the log |
| Lap number, running time, last 5 laps, best | GNSS plus `--line` | no `--line`, or no crossing |
| Speed, 30 s trace | **GNSS speed** (labelled GPS), not the VSS | no speed in the log |
| RPM bar | `Dash_Engine` (0x100), tach input on the Dash (TCAN-7) | RPM is 0 in the whole log |
| G circle, values, 1 s trail | processed IMU records | no IMU records |
| Ethanol %, fuel temperature | `Ethanol_Data` (0x300), only while `SignalValid` and not the default output | never valid |
| Oil temp, coolant temp, oil pressure | `DataLogger_Analog` / `OilPressure` | **always zero today**: the DataLogger firmware never sets them (no sensor curves yet) |

**From the reference screenshots, not possible because nothing records it:** throttle, injector pulse width, intake air temperature. Boost/MAP, AFR and fuel pressure are not logged either. Oil temperature and coolant have messages but no values yet (above). Yaw rate is logged but left out to keep the screen calm.

## Gaps

Nothing is interpolated. A value is held from its latest sample for a short time (GPS 0.5 s, IMU 0.2 s, RPM 0.2 s, slow channels 1.5 s) and then shows `--`; the map says `NO GPS` and the trace breaks. A lap touched by a gap or bad fix shows `no time`, and the running time blanks until the next crossing. Lap times' accuracy is not estimated (`docs/track-analysis.md`).

## IMU axes are not calibrated

The schema's vehicle frame (X forward, Y left) is provisional until GPSIMU-06, and gravity is not removed, so a tilted mounting adds a constant offset. The G panel says `UNCALIBRATED` while records carry no applied calibration. Remap with `--long-axis` (forward positive) and `--lat-axis` (left positive), e.g. `--long-axis=-y --lat-axis=x`. The dot shows where the driver is pushed: braking moves it up, a left-hand bend moves it right. Check on a real log: braking must give negative LONG.

## Speed

Only the panel pixels are drawn and ffmpeg holds each overlay frame between updates. Measured on the development Mac with generated flat backgrounds: 4K30, 30 s of video in 14 s (about 10 minutes for 20 minutes); 1080p30, 20 s in 3.4 s including loading. Real camera footage decodes and encodes more slowly. Loading a synthetic 20 minute log without raw IMU lines took 6 s.

Output is 8-bit H.264 (BT.709 overlay colours); 10-bit or HDR sources are converted to 8-bit without tone mapping. Audio is copied.

## Demo and test

    python scripts/make_overlay_demo.py /tmp/demo     # synthetic log + background, prints the command for a still
    python scripts/test_video_overlay.py

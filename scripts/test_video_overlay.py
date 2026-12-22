#!/usr/bin/env python3
"""Tests for video_overlay.py (TCAN-53) on the SYNTHETIC log of make_overlay_demo.py. Needs Pillow and ffmpeg.

    python test_video_overlay.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_overlay_demo as demo  # noqa: E402
import video_overlay as vo  # noqa: E402

START = demo.UNIX0 + 1  # UTC of the first sample


def main():
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, "LOG0001.CSV")
        truth = demo.write_log(log, laps=2, gap=(70, 74))  # the gap is inside lap 2
        data = vo.load([log], line=demo.line())

        # laps: found, timed, and the one with a data gap is not timed
        first, second = data["laps"]
        assert first["valid"] and abs(first["time"] - truth[0]) < 0.05, (first["time"], truth)
        assert not second["valid"], second

        # absent channels are hidden, logged ones are not
        assert not data["oil_temp"] and not data["coolant"] and not data["oil_press"]
        assert data["ethanol"] and data["rpm"] and data["speed"] and data["g"] and data["uncal"]

        # no value across the gap; values on both sides
        for key in ("pos", "speed", "g", "rpm", "ethanol"):
            assert data[key].at(START + 69.9) is not None, key
            assert data[key].at(START + 72) is None, key
        assert data["speed"].at(START + 74.05) is not None
        assert vo.lap_state(data, START + 72)[1] is None

        # axis mapping
        swapped = vo.load([log], long_axis=vo.axis("-y"), lat_axis=vo.axis("x"))
        t = START + 30
        assert swapped["g"].at(t) == (-data["g"].at(t)[1], data["g"].at(t)[0])

        # a real analog value makes its cell appear
        hot = os.path.join(d, "hot.csv")
        demo.write_log(hot, laps=1, analog=(105, 90, 4.2))
        h = vo.load([hot])
        assert h["oil_temp"].at(START + 10) == 105 and h["coolant"] and h["oil_press"]

        # end to end: panels are drawn, the middle of the frame is untouched, a wrong clock is refused
        bg, png = os.path.join(d, "background.mp4"), os.path.join(d, "a.png")
        demo.background(bg, 60, "640x360")
        line = ",".join(map(str, demo.line()))
        assert vo.main([bg, log, "-o", png, "--still", "55", "--line", line]) == 0
        from PIL import Image
        px = Image.open(png).convert("RGB")
        assert px.getpixel((320, 90))[0] > 200  # sky
        assert px.getpixel((320, 300))[0] < 120  # tarmac
        assert max(px.getpixel((15, 105))) < 100  # an empty corner of the lap panel, over the sky
        assert vo.main([bg, log, "-o", png, "--still", "1", "--offset", "100000"]) == 2
        clip = os.path.join(d, "c.mp4")
        assert vo.main([bg, log, "-o", clip, "--from", "20", "--duration", "1"]) == 0
        frames = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", clip])
        assert int(frames) == 30, frames
        # the output must never replace an input, however the path is spelled
        link = os.path.join(d, "link.mp4")
        os.symlink(bg, link)
        size = os.path.getsize(bg)
        try:
            vo.main([bg, log, "-o", link, "--duration", "1"])
            raise AssertionError("overwrote the input")
        except SystemExit as e:
            assert e.code == 2 and os.path.getsize(bg) == size

        # video that starts after its audio keeps that offset
        late, out = os.path.join(d, "late.mp4"), os.path.join(d, "late_out.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-itsoffset", "0.5", "-i", bg, "-f", "lavfi", "-t", "3", "-i", "sine", "-map", "0:v", "-map", "1:a",
                        "-t", "3", "-c:v", "copy", "-c:a", "aac", "-map_metadata", "0", late], check=True)
        assert vo.main([late, log, "-o", out]) == 0
        first = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=start_time", "-of", "csv=p=0", out]))
        assert abs(first - 0.5) < 0.1, first

        # a second file (new boot: t_ms restarts) with no time record must not borrow the first file's UTC, and garbage bytes must not crash
        boot = os.path.join(d, "LOG0002.CSV")
        with open(boot, "wb") as f:
            f.write(b"t_ms,dir,id,dlc,data\n5000,RX,100,4,B80B0000\n\xff\xfe\x00")
        assert vo.export_log([log, boot])["can"][-1]["utc_unix_us"] == ""
    print("PASS")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Baut die Bilder der README neu / rebuilds the README pictures (needs ffmpeg)."""
import pathlib
import subprocess
import sys

import cairo

wurzel = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(wurzel))
from poppy import DAUER, Radio, Uhr  # noqa: E402

FPS, SEKUNDEN = 20, 9
bilder = wurzel / "bilder"
bilder.mkdir(exist_ok=True)

gross = Uhr(1500)
f = cairo.ImageSurface(cairo.FORMAT_ARGB32, gross.breite, gross.hoehe)
gross.male(cairo.Context(f), ("17", "12"), ("17", "12"), 1)
f.write_to_png(str(bilder / "poppy.png"))

u, r = Uhr(760), Radio()
r.fahre(2.6, .16, "band", 0)
r.fahre(3.3, 2.2, "nadel", 640)
r.fahre(5.7, .6, "nadel", 655)
r.fahre(6.4, .8, "schieber", .8)
r.fahre(7.7, .16, "band", 1)
r.fahre(7.9, 1, "nadel", 852)
r.fahre(8.0, .7, "schieber", .25)
p = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{u.breite}x{u.hoehe}",
     "-r", str(FPS), "-i", "-", "-vf",
     "split[a][b];[a]palettegen=max_colors=160:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
     str(bilder / "demo.gif")], stdin=subprocess.PIPE)
for i in range(FPS * SEKUNDEN):
    t = i / FPS
    r.takt(t)
    f = cairo.ImageSurface(cairo.FORMAT_ARGB32, u.breite, u.hoehe)
    c = cairo.Context(f)
    c.set_source_rgb(.07, .09, .14)
    c.paint()
    u.male(c, ("19", "59"), ("20", "00"), min(1, max(0, (t - 1) / DAUER)), r.teile)
    p.stdin.write(bytes(f.get_data()))
p.stdin.close()
sys.exit(p.wait())

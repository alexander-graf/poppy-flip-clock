#!/usr/bin/env python3
"""Klappzahlen-Uhrenradio Poppy DR-216 (1975) als Desktop-Widget.
A 1975 flip clock radio, the Poppy DR-216, as a desktop widget.

poppy.py                                 oben rechts / top right
poppy.py --monitor DP-1 --rechts 400     Monitor, Abstand vom Rand / monitor, margin (--right)
poppy.py --bild x.png --zeit 17:12       nur ein Bild / render to a file (--image, --time)
Beenden / quit: pkill -f poppy.py

Die Klappzahlen fallen jede Minute. Alle paar Minuten sucht sich das Radio einen anderen Sender,
drückt eine Taste oder verstellt den Schieber (sofort: pkill -USR1 -f poppy.py, nie: --ruhig).
The flaps fall every minute. Every few minutes the radio tunes, presses a button or moves
the slider (right now: pkill -USR1 -f poppy.py, never: --quiet).
"""
import argparse
import ctypes
import json
import math
import os
import random
import signal
import subprocess
import sys
import time

import cairo

BREITE = 760               # Pixel, alles andere skaliert mit
RECHTS, OBEN = 30, 14      # Abstand zum Rand (oben: unter der Leiste)
DAUER = 0.55               # Sekunden je Klappvorgang
PAUSE = 2, 5               # Minuten zwischen zwei Bewegungen am Radio (zufällig dazwischen)

W, H = 1000, 480           # Zeichenkoordinaten
SCHRIFT = "Nimbus Sans"
KARTEN = ((266, 214, 84, 98), (364, 214, 84, 98))      # Stunde, Minute: x, y, b, h


SKALA = 606, 212, 290, 124                              # Ausschnitt mit der Senderskala
# Stellung der beweglichen Teile, 0..1; band/wecken: 1 = gedrückt
RUHE = {"nadel": 852, "schieber": .25, "band": 1, "wecken": 0, "schalter": 1}
# Nadelstellungen in den Maßen von skala(); MW trifft die Sendernamen, UKW irgendwas
SENDER = 540, 605, 635, 688, 717, 770, 780, 852, 905, 973, 1020
UKW = 545, 1000

# ---------- Helfer ----------

def rund(c, x, y, b, h, r):
    """Rechteck mit runden Ecken; r = Zahl oder (ol, or, ur, ul)."""
    ol, o_r, ur, ul = r if isinstance(r, tuple) else (r,) * 4
    c.new_sub_path()
    c.arc(x + b - o_r, y + o_r, o_r, -math.pi / 2, 0)
    c.arc(x + b - ur, y + h - ur, ur, 0, math.pi / 2)
    c.arc(x + ul, y + h - ul, ul, math.pi / 2, math.pi)
    c.arc(x + ol, y + ol, ol, math.pi, 1.5 * math.pi)
    c.close_path()


def vieleck(c, punkte):
    c.move_to(*punkte[0])
    for p in punkte[1:]:
        c.line_to(*p)
    c.close_path()


def verlauf(x0, y0, x1, y1, *stufen):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for pos, farbe in stufen:
        g.add_color_stop_rgba(pos, *(farbe if len(farbe) == 4 else (*farbe, 1)))
    return g


def hexf(s, a=1.0):
    return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def text(c, s, x, y, gr, farbe, fett=False, kursiv=False, mitte=False, sx=1.0):
    c.select_font_face(SCHRIFT, cairo.FONT_SLANT_ITALIC if kursiv else cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if fett else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(gr)
    e = c.text_extents(s)
    c.save()
    c.translate(x - (e.x_bearing + e.width / 2) * sx if mitte else x, y)
    c.scale(sx, 1)
    c.move_to(0, 0)
    c.set_source_rgba(*farbe)
    c.text_path(s)          # als Pfad: Hinting schneidet winzige Schrift sonst ab
    c.fill()
    c.restore()
    return e.width * sx


# ---------- Gehäuse (steht still) ----------

def oben(u, v):
    """Punkt auf der Deckfläche: u links-rechts 0..1, v hinten-vorn 0..1."""
    t = v ** 1.15
    links, rechts = 118 - 90 * t, 882 + 90 * t
    return links + (rechts - links) * u, 34 + 134 * t


def flaeche(c, u0, v0, u1, v1):
    vieleck(c, [oben(u0, v0), oben(u1, v0), oben(u1, v1), oben(u0, v1)])


def deckel(c):
    c.move_to(136, 30)
    c.line_to(864, 30)
    c.curve_to(880, 30, 888, 36, 896, 48)
    c.line_to(978, 180)
    c.line_to(22, 180)
    c.line_to(104, 48)
    c.curve_to(112, 36, 120, 30, 136, 30)
    c.close_path()
    c.set_source(verlauf(0, 30, 0, 180, (0, hexf("cfc295")), (.5, hexf("dccfa2")), (1, hexf("e9ddb4"))))
    c.fill()
    # Lochgitter
    n, m = 34, 10
    for j in range(m):
        for i in range(n):
            u, v = .045 + .91 * i / n, .06 + .50 * j / m
            flaeche(c, u, v, u + .91 / n * .66, v + .50 / m * .68)
            c.set_source_rgba(*hexf("8d7f55"))
            c.fill()
            flaeche(c, u, v + .018, u + .91 / n * .66, v + .50 / m * .68)     # Lochwand im Licht
            c.set_source_rgba(*hexf("b5a878"))
            c.fill()
    # Beschriftung
    for spalte, u in ((("Lautstärke", "---- / ----"), .05), (("Frequenz", "MW", "UKW"), .15),
                      (("Wecken", "Summer", "Radio"), .235), (("<- Ein", "0  Aus", "-> Autom."), .315)):
        for k, s in enumerate(spalte):
            x, y = oben(u, .70 + k * .085)
            text(c, s, x, y, 9, hexf("3a352a", .9), fett=True, kursiv=True)
    # Mulde mit Alublech
    flaeche(c, .515, .60, .965, .925)
    c.set_source_rgba(*hexf("a3966a"))
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(7)
    c.stroke_preserve()
    c.fill()
    flaeche(c, .52, .645, .96, .925)
    c.set_source(verlauf(560, 0, 940, 0, (0, hexf("a9adb2")), (.35, hexf("d5d8db")),
                         (.6, hexf("b4b8bd")), (1, hexf("c9ccd0"))))
    c.fill()
    # Schieber-Schlitz
    x, y = oben(.60, .80)
    rund(c, x, y - 4, 118, 8, 4)
    c.set_source_rgba(*hexf("d9cc9e"))
    c.fill()
    rund(c, x + 3, y - 2, 112, 4, 2)
    c.set_source_rgba(*hexf("2a2822"))
    c.fill()


def tasten(c, t):
    """Schieber, zwei Rasttasten und Schalter; t = Stellungen, siehe RUHE."""
    c.save()
    c.rectangle(0, 0, W, 158)                           # die Front verdeckt den Fuß der Tasten
    c.clip()
    for x, y, b, rille in ((612 + 78 * t["schieber"], 116, 46, True),          # Lautstärke
                           (782, 112 + 10 * t["band"], 46, False),             # MW / UKW
                           (834, 112 + 10 * t["wecken"], 48, False),           # Summer / Radio
                           (884 + 19 * t["schalter"], 117, 46, True)):         # Ein / Aus / Autom.
        rund(c, x - b / 2 - 2, y + 8, b + 6, 36, 5)
        c.set_source_rgba(0, 0, 0, .35)
        c.fill()
        rund(c, x - b / 2, y, b, 40, 5)
        c.set_source(verlauf(0, y, 0, y + 40, (0, hexf("c3c7cd")), (.55, hexf("a2a7ae")),
                             (.62, hexf("868b93")), (1, hexf("60656d"))))
        c.fill()
        if rille:
            for dx, f in ((-b * .3, hexf("dfe3e8")), (-1, hexf("33363b")), (b * .27, hexf("dfe3e8"))):
                rund(c, x + dx, y + 2, 2.5, 34, 1)
                c.set_source_rgba(*f)
                c.fill()
        else:
            rund(c, x - b / 2 + 7, y + 4, b - 14, 17, 3)
            c.set_source(verlauf(0, y + 4, 0, y + 21, (0, hexf("7f858d")), (1, hexf("b9bec5"))))
            c.fill_preserve()
            c.set_source_rgba(*hexf("e2e5e9", .7))
            c.set_line_width(1)
            c.stroke()
    c.restore()


def fenster(c, x, y, b, h, r, innen):
    """Cremefarbener Trichter in der schwarzen Front mit dunklem Ausschnitt `innen`."""
    ix, iy, ib, ih = innen
    ax, ay, ex, ey = x - 30, y - 30, x + b + 30, y + h + 30
    c.save()
    rund(c, x, y, b, h, r)
    c.clip()
    seiten = (
        ([(ax, ay), (ex, ay), (ex, y), (ix + ib, iy), (ix, iy), (ax, y)], "b9ac80", "a0936a"),
        ([(ax, ay), (x, y), (ix, iy), (ix, iy + ih), (x, y + h), (ax, ey)], "cfc398", "bcaf84"),
        ([(ex, ay), (x + b, y), (ix + ib, iy), (ix + ib, iy + ih), (x + b, y + h), (ex, ey)], "e2d7ae", "cabd91"),
        ([(ax, ey), (x, y + h), (ix, iy + ih), (ix + ib, iy + ih), (x + b, y + h), (ex, ey)], "d3c79b", "f0e6c2"),
    )
    c.set_source_rgba(*hexf("cfc398"))
    c.paint()
    for punkte, f0, f1 in seiten:
        vieleck(c, punkte)
        c.set_source(verlauf(0, y, 0, y + h, (0, hexf(f0)), (1, hexf(f1))))
        c.fill()
    rund(c, ix, iy, ib, ih, 4)
    c.set_source_rgba(*hexf("15161a"))
    c.fill()
    c.restore()
    rund(c, x, y, b, h, r)
    c.set_source_rgba(*hexf("fff6d8", .45))
    c.set_line_width(1.2)
    c.stroke()


def weckscheibe(c, ix, iy, ib, ih):
    c.save()
    c.rectangle(ix, iy, ib, ih)
    c.clip()
    mitte = iy + ih / 2
    for k in range(-13, 14):
        w = k * .115
        y = mitte + math.sin(w) * ih * .56
        hell = max(0, math.cos(w)) ** 1.5
        voll = k % 4 == 0
        c.set_source_rgba(.85, .85, .87, .85 * hell)
        c.set_line_width(1.3 if voll else .8)
        c.move_to(ix + (4 if voll else ib * .55), y)
        c.line_to(ix + ib - 8, y)
        c.stroke()
        if voll:
            text(c, str(11 - k // 4), ix + ib * .42, y - 3, 12, (.88, .88, .9, hell), mitte=True)
    vieleck(c, [(ix + ib, mitte - 6), (ix + ib - 12, mitte), (ix + ib, mitte + 6)])
    c.set_source_rgba(*hexf("d8392b"))
    c.fill()
    c.set_source(verlauf(0, iy, 0, iy + ih, (0, (0, 0, 0, .75)), (.35, (0, 0, 0, 0)),
                         (.65, (0, 0, 0, 0)), (1, (0, 0, 0, .75))))
    c.paint()
    c.restore()


def logo(c, x, y):
    """Schriftzug, nach Foto 1 nachgezogen (Fotokoordinaten, Ursprung links oben)."""
    c.save()
    c.translate(x, y)
    c.scale(.152, .152)
    c.translate(-115, -115)
    c.set_source_rgba(*hexf("cfd0dc"))
    c.set_line_width(21)
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(108, 141)
    c.curve_to(135, 118, 190, 126, 222, 126)
    c.curve_to(262, 130, 236, 196, 176, 192)
    c.stroke()
    c.move_to(192, 128)
    c.line_to(138, 246)
    c.stroke()

    def oval(mx, my):
        c.save()
        c.translate(mx, my)
        c.transform(cairo.Matrix(1, 0, -.35, 1, 0, 0))
        c.scale(27, 25)
        c.new_sub_path()
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.stroke()
    oval(278, 186)
    for px in (0, 94):
        oval(378 + px, 182)
        c.move_to(364 + px, 148)
        c.line_to(316 + px, 254)
        c.stroke()
    c.move_to(536, 146)
    c.curve_to(510, 205, 520, 212, 566, 190)
    c.stroke()
    c.move_to(602, 118)
    c.curve_to(560, 215, 548, 246, 498, 232)
    c.stroke()
    c.rectangle(632, 104, 72, 126)
    c.set_source_rgba(*hexf("3f8f55"))
    c.fill()
    c.set_source_rgba(*hexf("cfe6d2"))
    c.set_line_width(12)
    c.arc(686, 146, 20, .5 * math.pi, 1.5 * math.pi)
    c.stroke()
    c.arc(650, 196, 20, -.5 * math.pi, .5 * math.pi)
    c.stroke()
    c.set_line_width(5)
    c.set_source_rgba(*hexf("cfd0dc", .8))
    c.arc(738, 104, 15, 0, 2 * math.pi)
    c.stroke()
    c.restore()


def skala(c, ix, iy, ib, ih):
    """Senderskala nach Foto 3; D rechnet dessen Pixel um."""
    def D(x, y):
        return ix + (x - 320) * ib / 830, iy + (y - 258) * ih / 257
    weiss = hexf("d4d5da", .92)
    linie = hexf("c9cad0", .55)
    c.save()
    c.rectangle(ix, iy, ib, ih)
    c.clip()
    x0, y0 = D(350, 262)
    x1, y1 = D(1114, 484)
    rund(c, x0, y0, x1 - x0, y1 - y0, 9)
    c.set_source_rgba(*linie)
    c.set_line_width(1.1)
    c.stroke_preserve()
    c.clip()
    reihen = [258, 280, 312, 343, 374, 403, 433, 462, 486]
    c.set_line_width(.8)
    for r in reihen[1:-1]:
        c.move_to(x0, D(0, r)[1])
        c.line_to(x1, D(0, r)[1])
    c.stroke()
    def zahlen(xs, werte):
        return [(x, str(w)) for x, w in zip(xs, werte)]
    texte = {
        1: [(374, "LOG")] + zahlen((518, 577, 630, 681, 736, 787, 838, 893, 944, 994, 1038), range(11)),
        2: [(374, "UKW MHz")] + zahlen((545, 630, 703, 762, 830, 900, 990), (88, 92, 96, 100, 104, 106, 108)),
        4: [(374, "MW"), (440, "KHz")] + zahlen((545, 628, 707, 760, 822, 886, 948, 1010),
                                              (54, 60, 70, 80, 100, 120, 140, 160)),
        5: [(560, "Stuttgart"), (665, "SWF"), (726, "Hilversum"), (832, "NDR·WDR"), (943, "Saarb."), (1017, "DLF")],
        6: [(511, "Berom."), (602, "Frankf."), (692, "RIAS"), (760, "Bayr."), (818, "RDF"), (872, "AFN·St."),
            (955, "DLF"), (1002, "Lux.")],
    }
    for r in range(8):
        belegt = []
        ya, yb = D(0, reihen[r])[1], D(0, reihen[r + 1])[1]
        for x, s in texte.get(r, []):
            X = D(x, 0)[0]
            b = text(c, s, X, yb - 3, 10.2 if r < 5 else 8.8, weiss, sx=.92 if r < 5 else .80)
            belegt.append((X - 2, X + b + 3))
        if r in (5, 6):
            belegt.append((D(505, 0)[0], D(1075, 0)[0]))
        c.set_source_rgba(*linie)
        c.set_line_width(.8)
        for k in range(18):
            X = D(371 + k * 41, 0)[0]
            if not any(a < X < b for a, b in belegt):
                c.move_to(X, ya)
                c.line_to(X, yb)
        c.stroke()
    c.restore()


def nadel(c, x):
    """Klarer Kunststoffträger mit oranger Linie; x wie in SENDER."""
    ix, iy, ib, ih = SKALA
    X = ix + (x - 320) * ib / 830
    c.rectangle(X - 10, iy, 20, ih)
    c.set_source(verlauf(X - 10, 0, X + 10, 0, (0, (1, 1, 1, .30)), (.15, (1, 1, 1, .07)),
                         (.85, (1, 1, 1, .10)), (1, (1, 1, 1, .28))))
    c.fill()
    c.rectangle(X - 1.6, iy, 3.2, ih)
    c.set_source_rgba(*hexf("ff6a26"))
    c.fill()


def gehaeuse(c):
    # weicher Schatten darunter
    c.save()
    c.translate(500, 440)
    c.scale(490, 30)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    g.add_color_stop_rgba(0, 0, 0, 0, .75)
    g.add_color_stop_rgba(.75, 0, 0, 0, .45)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(g)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.fill()
    c.restore()

    deckel(c)
    # Front, oben weich in den Deckel gerundet
    rund(c, 20, 158, 960, 280, (34, 34, 30, 30))
    c.set_source(verlauf(0, 158, 0, 438, (0, hexf("e9ddb4")), (.05, hexf("fbf3d6")), (.13, hexf("eee3bd")),
                         (.8, hexf("dfd3a7")), (.95, hexf("c2b588")), (1, hexf("998c62"))))
    c.fill()
    rund(c, 20, 158, 960, 280, (34, 34, 30, 30))
    c.set_source(verlauf(20, 0, 980, 0, (0, (.3, .25, .1, .35)), (.03, (0, 0, 0, 0)),
                         (.97, (0, 0, 0, 0)), (1, (.3, .25, .1, .4))))
    c.fill()

    # schwarze Front
    rund(c, 95, 186, 830, 212, 42)
    c.set_source_rgba(*hexf("8f8359"))
    c.fill()
    rund(c, 97, 188, 826, 208, 40)
    c.set_source(verlauf(97, 188, 500, 520, (0, hexf("1d1f26")), (.5, hexf("0d0e12")), (1, hexf("16181d"))))
    c.fill()

    innen = (170, 212, 44, 128)
    fenster(c, 152, 200, 76, 184, (20, 8, 12, 24), innen)
    weckscheibe(c, *innen)
    fenster(c, 240, 200, 234, 184, 20, (256, 210, 202, 126))
    fenster(c, 590, 200, 322, 184, (18, 26, 26, 18), SKALA)
    skala(c, *SKALA)

    logo(c, 482, 267)
    text(c, "DIGITAL · UHREN · RADIO", 532, 304, 7.6, hexf("c4c5cf"), mitte=True)
    text(c, "MODELL   DR·216", 532, 315, 7.6, hexf("c4c5cf"), mitte=True)

    # Glimmlampe zwischen den Klappen
    glimm(c, 357, 320, 30, .5)
    glimm(c, 357, 350, 62, .2)
    c.rectangle(351, 214, 12, 98)
    c.set_source_rgba(*hexf("08080a"))
    c.fill()
    glimm(c, 357, 298, 16, .9)


def glimm(c, x, y, r, a):
    c.save()
    c.rectangle(246, 206, 222, 172)
    c.clip()
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, 1, .42, .16, a)
    g.add_color_stop_rgba(.4, 1, .25, .10, a * .45)
    g.add_color_stop_rgba(1, 1, .2, .1, 0)
    c.set_source(g)
    c.paint()
    c.restore()


def glas(c):
    """Spiegelung der Scheibe, liegt über allem."""
    c.save()
    rund(c, 97, 188, 826, 208, 40)
    c.clip()
    for x, b, a in ((300, 120, .045), (440, 30, .035), (800, 150, .05)):
        vieleck(c, [(x, 188), (x + b, 188), (x + b - 90, 396), (x - 90, 396)])
        c.set_source(verlauf(0, 188, 0, 396, (0, (1, 1, 1, a * 1.6)), (1, (1, 1, 1, a * .3))))
        c.fill()
    c.restore()


# ---------- Klappzahlen ----------

def karte(zahl, b, h, s):
    """Ganze Klappkarte als Bild, s = Pixel je Einheit."""
    f = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(b * s), math.ceil(h * s))
    c = cairo.Context(f)
    c.scale(s, s)
    rund(c, 0, 0, b, h, 4)
    c.set_source(verlauf(0, 0, 0, h, (0, hexf("2b2c33")), (.49, hexf("24252b")), (.51, hexf("1f2026")), (1, hexf("26272d"))))
    c.fill()
    c.select_font_face(SCHRIFT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(95)
    c.set_source_rgba(*hexf("dcdde3"))
    grund = h / 2 - (lambda e: e.y_bearing + e.height / 2)(c.text_extents("1"))
    for i, z in enumerate(zahl):
        e = c.text_extents(z)
        c.save()
        c.translate(b * (.27 + .46 * i), grund)
        c.scale(.65, 1)
        c.move_to(-e.x_bearing - e.width / 2, 0)
        c.show_text(z)
        c.restore()
    return f


def klappe(c, bild, s, k, winkel):
    """Fallendes Blatt: 0 = steht oben, pi = liegt unten. Streifenweise wegen der Perspektive."""
    x, y, b, h = k
    halb, n = h / 2, 40
    hoch, vor = math.cos(winkel), math.sin(winkel)
    c.save()
    c.rectangle(x - 6, y - 4, b + 12, h + 8)
    c.clip()
    streifen = []
    for i in range(n):
        a0, a1 = halb * i / n, halb * (i + 1) / n
        g0, g1 = 1 + vor * a0 / 520, 1 + vor * a1 / 520
        ya, yb = y + halb - hoch * a0 * g0, y + halb - hoch * a1 * g1
        q = halb - a1 if hoch > 0 else halb + a0        # Zeile in der Karte
        streifen.append((min(ya, yb), abs(ya - yb), q, (g0 + g1) / 2))
    for oben_y, dicke, q, g in streifen:
        if dicke < .02:
            continue
        c.save()
        c.rectangle(x - 8, oben_y - .2, b + 16, dicke + .4)
        c.clip()
        c.translate(x + b / 2, oben_y)
        c.scale(g, dicke / (halb / n))
        c.translate(-b / 2, -q)
        c.scale(1 / s, 1 / s)
        c.set_source_surface(bild, 0, 0)
        c.paint()
        # Licht kommt von oben: fallendes Blatt wird erst dunkel, dann wieder hell
        c.set_source_rgba(0, 0, 0, .55 * vor)
        c.paint()
        c.restore()
    c.restore()


def karten_malen(c, k, alt, neu, s, phase):
    x, y, b, h = k

    def halbe(bild, unten):
        c.save()
        c.rectangle(x, y + (h / 2 if unten else 0), b, h / 2)
        c.clip()
        c.translate(x, y)
        c.scale(1 / s, 1 / s)
        c.set_source_surface(bild, 0, 0)
        c.paint()
        c.restore()
    halbe(neu, False)
    halbe(neu if phase >= 1 else alt, True)
    if phase < 1:
        winkel = math.pi * phase ** 2                   # fällt wie von der Schwerkraft gezogen
        c.rectangle(x, y + h / 2, b, h / 2)             # Schatten auf das untere Blatt
        c.set_source_rgba(0, 0, 0, .45 * math.sin(winkel))
        c.fill()
        klappe(c, alt if winkel < math.pi / 2 else neu, s, k, winkel)
    # Spalt und Halterungen
    c.rectangle(x, y + h / 2 - .8, b, 1.6)
    c.set_source_rgba(0, 0, 0, .85)
    c.fill()
    for kx in (x - 2, x + b - 2):
        rund(c, kx, y + h / 2 - 9, 4, 18, 1)
        c.set_source_rgba(*hexf("0a0a0c"))
        c.fill()


class Uhr:
    """Zeichnet alles; das Gehäuse liegt fertig als zwei Bilder vor."""
    def __init__(self, breite, faktor=1, hell=1):
        self.hell = hell                                # Gehäuse und Tasten; Ziffern und Nadel bleiben
        self.s = breite / W
        self.p = self.s * faktor
        self.breite, self.hoehe = breite, math.ceil(H * self.s)
        self.unten, self.oben = self.schicht(gehaeuse), self.schicht(glas)
        self.bilder = {}

    def schicht(self, malen):
        f = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(W * self.p), math.ceil(H * self.p))
        c = cairo.Context(f)
        c.scale(self.p, self.p)
        malen(c)
        if malen is gehaeuse:
            self.dimme(c)
        return f

    def dimme(self, c):
        if self.hell < 1:
            c.set_operator(cairo.OPERATOR_ATOP)
            c.set_source_rgba(0, 0, 0, 1 - self.hell)
            c.paint()
            c.set_operator(cairo.OPERATOR_OVER)

    def karte(self, zahl):
        if zahl not in self.bilder:
            if len(self.bilder) > 8:
                self.bilder.clear()
            self.bilder[zahl] = karte(zahl, *KARTEN[0][2:], self.p * 2)
        return self.bilder[zahl]

    def male(self, c, alt, neu, phase, teile=RUHE):
        """alt/neu = ("17", "12"), phase 0..1, teile wie RUHE."""
        def lege(f):
            c.save()
            c.scale(self.s / self.p, self.s / self.p)
            c.set_source_surface(f, 0, 0)
            c.paint()
            c.restore()
        lege(self.unten)
        c.save()
        c.scale(self.s, self.s)
        for k, a, n in zip(KARTEN, alt, neu):
            karten_malen(c, k, self.karte(a), self.karte(n), self.p * 2, 1 if a == n else phase)
        glimm(c, 357, 310, 26, .3)
        c.push_group()
        tasten(c, teile)
        self.dimme(c)
        c.pop_group_to_source()
        c.paint()
        nadel(c, teile["nadel"])
        c.restore()
        lege(self.oben)


class Radio:
    """Bewegt Nadel, Tasten, Schieber und Schalter wie von Geisterhand."""
    def __init__(self, teile=RUHE, zufall=random):
        self.teile, self.zufall = dict(teile), zufall
        self.fahrten = []                               # (Start, Dauer, Teil, von oder None, nach)

    def szene(self, t):
        """Denkt sich ab Zeitpunkt t etwas aus."""
        z, T = self.zufall, self.teile
        was = z.choices(("sender", "laut", "wecken", "schalter"), (6, 2, 1, 1))[0]
        if was == "sender":
            band = T["band"]
            if z.random() < .4:                         # erst umschalten, dann suchen
                band = 1 - band
                t = self.fahre(t, .16, "band", band) + z.uniform(.5, 1)
            while True:
                ziel = z.choice(SENDER) if band else z.uniform(*UKW)
                if abs(ziel - T["nadel"]) > 60:
                    break
            weit = 1 if ziel > T["nadel"] else -1
            vorbei = min(1060, max(515, ziel + weit * z.uniform(8, 20)))
            t = self.fahre(t, 1 + abs(vorbei - T["nadel"]) / 130, "nadel", vorbei) + .25
            t = self.fahre(t, .7, "nadel", ziel) + .4    # zurück, bis es nicht mehr rauscht
        if was == "laut" or was == "sender" and z.random() < .4:
            while True:
                ziel = z.random()
                if abs(ziel - T["schieber"]) > .2:
                    break
            self.fahre(t, .5 + abs(ziel - T["schieber"]), "schieber", ziel)
        elif was == "wecken":
            self.fahre(t, .16, "wecken", 1 - T["wecken"])
        elif was == "schalter":
            self.fahre(t, .22, "schalter", z.choice([p for p in (0, .5, 1) if p != T["schalter"]]))

    def fahre(self, start, dauer, teil, nach):
        self.fahrten.append((start, dauer, teil, None, nach))
        return start + dauer

    def takt(self, t):
        """Stellungen für den Zeitpunkt t setzen; True, solange sich noch etwas bewegt."""
        rest = []
        for start, dauer, teil, von, nach in self.fahrten:
            if t >= start:
                if von is None:
                    von = self.teile[teil]
                p = min(1, (t - start) / dauer)
                self.teile[teil] = von + (nach - von) * p * p * (3 - 2 * p)
                if p == 1:
                    self.teile[teil] = nach
                    continue
            rest.append((start, dauer, teil, von, nach))
        self.fahrten = rest
        return bool(rest)


def jetzt():
    return time.strftime("%H"), time.strftime("%M")


# ---------- Fenster ----------

def monitor_position(name):
    """(x, y) eines Monitors. GTK 3 kennt unter Wayland die Anschlussnamen nicht, also den Compositor fragen."""
    for befehl, lies in (
        (["hyprctl", "monitors", "-j"], lambda m: (m["x"], m["y"])),
        (["swaymsg", "-r", "-t", "get_outputs"], lambda m: (m["rect"]["x"], m["rect"]["y"])),
        (["wlr-randr", "--json"], lambda m: (m["position"]["x"], m["position"]["y"])),
    ):
        try:
            aus = subprocess.run(befehl, capture_output=True, check=True, timeout=5).stdout
            return {m["name"]: lies(m) for m in json.loads(aus) if m.get("active", m.get("enabled", True))}.get(name)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            continue
    return None


def lade_gtk():
    """GTK laden. Rückgabe: gtk-layer-shell oder None, wenn es ein X11-Fenster werden muss (GNOME, X11)."""
    global Gdk, GLib, Gtk
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_foreign("cairo")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError) as e:
        raise SystemExit(f"Es fehlt ein Paket, siehe README / missing package, see README:\n  {e}")
    if not Gtk.init_check()[0]:
        raise SystemExit("Keine grafische Sitzung gefunden / no graphical session found")
    if "Wayland" not in type(Gdk.Display.get_default()).__name__:
        return None
    try:
        lib = ctypes.CDLL("libgtk-layer-shell.so.0")
        if lib.gtk_layer_is_supported():
            return lib
    except OSError as e:
        print(f"gtk-layer-shell fehlt, nehme XWayland / missing, using XWayland: {e}", file=sys.stderr)
    # GNOME: kein layer-shell. Über XWayland gibt es dafür den Fenstertyp "Desktop".
    if not os.environ.get("DISPLAY"):
        raise SystemExit("Weder layer-shell noch XWayland / neither layer-shell nor XWayland available")
    os.environ["GDK_BACKEND"] = "x11"
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), *sys.argv[1:]])


def widget(o):
    L = lade_gtk()
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    z = {"fenster": None, "alt": jetzt(), "neu": jetzt(), "start": None, "geplant": 0, "uhr": None}
    radio = Radio()

    def male(_w, c):
        c.set_operator(cairo.OPERATOR_SOURCE)
        c.set_source_rgba(0, 0, 0, 0)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        ph = 1 if z["start"] is None else min(1, (time.monotonic() - z["start"]) / DAUER)
        z["uhr"].male(c, z["alt"], z["neu"], ph, radio.teile)
        return True

    def neu_malen(*flaechen):
        if z["fenster"]:
            s = z["uhr"].s                              # nur, was sich bewegt
            for f in flaechen:
                z["fenster"].queue_draw_area(*(int(v * s) for v in f))

    def bild():
        neu_malen((240, 200, 236, 186))
        if time.monotonic() - z["start"] < DAUER:
            return True
        z["start"], z["alt"] = None, z["neu"]
        return False

    def sekunde():
        t = jetzt()
        if t != z["neu"] and z["start"] is None:
            z["alt"], z["neu"], z["start"] = z["neu"], t, time.monotonic()
            GLib.timeout_add(16, bild)
        GLib.timeout_add(1010 - int(time.time() * 1000) % 1000, sekunde)
        return False

    def dreht():
        weiter = radio.takt(time.monotonic())
        neu_malen((580, 100, 360, 62), (600, 206, 302, 136))
        return weiter

    def spiele():
        if not radio.fahrten:
            radio.szene(time.monotonic())
            GLib.timeout_add(16, dreht)

    def von_selbst():
        spiele()
        GLib.timeout_add(int(random.uniform(*PAUSE) * 60000), von_selbst)
        return False

    def finde_monitor():
        d = Gdk.Display.get_default()
        alle = [d.get_monitor(i) for i in range(d.get_n_monitors())]
        if not o.monitor:
            return d.get_primary_monitor() or (alle[0] if alle else None)
        ziel = monitor_position(o.monitor) if L else None
        for m in alle:
            g = m.get_geometry()
            if (g.x, g.y) == ziel or not L and m.get_model() == o.monitor:
                return m
        print(f"Monitor {o.monitor} nicht gefunden / not found", file=sys.stderr)
        return None

    def baue():
        z["geplant"] = 0
        if z["fenster"]:
            z["fenster"].destroy()
            z["fenster"] = None
        m = finde_monitor()
        if m:
            z["uhr"] = Uhr(o.breite, m.get_scale_factor(), o.hell)
            f = z["fenster"] = Gtk.Window()
            f.set_app_paintable(True)
            f.set_visual(f.get_screen().get_rgba_visual())
            f.set_size_request(z["uhr"].breite, z["uhr"].hoehe)
            if L:
                p = ctypes.c_void_p(hash(f))
                L.gtk_layer_init_for_window(p)
                L.gtk_layer_set_namespace(p, b"poppy")
                L.gtk_layer_set_monitor(p, ctypes.c_void_p(hash(m)))
                L.gtk_layer_set_layer(p, 1)             # bottom: über dem Hintergrund, unter allen Fenstern
                for kante, rand in ((1, o.rechts), (2, o.oben)):
                    L.gtk_layer_set_anchor(p, kante, 1)
                    L.gtk_layer_set_margin(p, kante, rand)
            else:
                f.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
                f.set_decorated(False)
                f.set_accept_focus(False)
                f.set_skip_taskbar_hint(True)
                f.set_skip_pager_hint(True)
                f.set_keep_below(True)
                f.stick()
                g = m.get_workarea()
                f.move(g.x + g.width - z["uhr"].breite - o.rechts, g.y + o.oben)
            f.connect("draw", male)
            f.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
            f.show_all()
        return False

    def plane(*_):                                      # Monitor kam/ging: kurz warten, neu aufbauen
        if z["geplant"]:
            GLib.source_remove(z["geplant"])
        z["geplant"] = GLib.timeout_add(1500, baue)

    d = Gdk.Display.get_default()
    d.connect("monitor-added", plane)
    d.connect("monitor-removed", plane)
    baue()
    sekunde()
    signal.signal(signal.SIGUSR1, lambda *_: spiele())
    if not o.ruhig:
        GLib.timeout_add(int(random.uniform(*PAUSE) * 60000), von_selbst)
    Gtk.main()


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--monitor", help="z. B. / e.g. DP-1")
    a.add_argument("--rechts", "--right", type=int, default=RECHTS, help="Abstand rechts / right margin")
    a.add_argument("--oben", "--top", type=int, default=OBEN, help="Abstand oben / top margin")
    a.add_argument("--breite", "--width", type=int, default=BREITE, help="Breite / width in px")
    a.add_argument("--hell", "--brightness", type=float, default=1, help="Gehäuse dunkler / dim the case, 0..1")
    a.add_argument("--ruhig", "--quiet", action="store_true", help="nur die Uhr bewegt sich / only the clock moves")
    a.add_argument("--bild", "--image", help="PNG statt Fenster / write a PNG, no window")
    a.add_argument("--zeit", "--time", default="17:12", help="nur mit / only with --bild")
    a.add_argument("--vorher", "--before", default="17:11", help="Zeit davor / previous time")
    a.add_argument("--phase", type=float, default=1, help="Klappvorgang / flip progress 0..1")
    o = a.parse_args()
    if o.bild:
        u = Uhr(o.breite, hell=o.hell)
        f = cairo.ImageSurface(cairo.FORMAT_ARGB32, u.breite, u.hoehe)
        c = cairo.Context(f)
        u.male(c, o.vorher.split(":"), o.zeit.split(":"), o.phase)
        f.write_to_png(o.bild)
    else:
        widget(o)

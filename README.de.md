<div align="center">

# poppy-flip-clock

**Ein Klappzahlen-Radiowecker von 1975 auf dem Linux-Desktop. Die Klappen fallen wirklich.**

[🇺🇸 English](README.md) · 🇩🇪 Deutsch

![Demo](bilder/demo.gif)

</div>

Das ist der **Poppy DR-216**, ein Digital-Uhrenradio aus den Siebzigern, nachgezeichnet als Desktop-Widget. Es sitzt auf dem Hintergrundbild, unter allen Fenstern, und Klicks gehen hindurch.

- **Jede Minute** fällt eine Klappe, mit Perspektive und Schatten. Zur vollen Stunde fallen beide.
- **Alle paar Minuten** macht das Radio, was es will: Die Nadel sucht einen anderen Sender, läuft ein Stück zu weit und pendelt sich ein. Die Tasten für MW/UKW und Summer/Radio rasten ein, der Lautstärkeschieber wandert, der Schalter für Ein/Aus/Autom. springt um.
- Zwischen den Klappen glimmt die Lampe, wie es sich gehört.

Alles ist im Code gezeichnet (cairo). Keine Bilddateien, kein Bauen, nichts zu kompilieren. Es macht keinen Ton und spielt kein Radio.

![Poppy DR-216](bilder/poppy.png)

## Läuft das bei mir?

| Desktop | |
|---|---|
| Hyprland auf Gentoo | ✅ täglich im Einsatz |
| sway auf Ubuntu 22.04 und 24.04 | ✅ in Containern getestet |
| GNOME auf Ubuntu 22.04 und 24.04, Wayland und X11 | ✅ in Containern mit Mutter getestet, dem Fenstermanager von GNOME, nicht mit einer vollen GNOME-Sitzung |
| andere Compositoren mit `wlr-layer-shell`, andere X11-Desktops | sollte gehen, nicht getestet |

Wo `wlr-layer-shell` fehlt, etwa bei GNOME, wird das Widget von selbst zum Desktop-Fenster über XWayland.

## Installieren

### 1. Pakete

**Ubuntu**

```sh
sudo apt install git python3-gi python3-gi-cairo gir1.2-gtk-3.0 libgtk-layer-shell0 fonts-urw-base35
```

**Gentoo**

```sh
sudo emerge --ask --noreplace dev-python/pygobject dev-python/pycairo x11-libs/gtk+:3 gui-libs/gtk-layer-shell media-fonts/urw-fonts
```

Auf Gentoo braucht `x11-libs/gtk+` das USE-Flag `wayland` (für GNOME oder X11 auch `X`) und `dev-python/pygobject` das Flag `cairo`.

Die Schrift ist Nimbus Sans. Ohne sie nimmt das Widget die serifenlose Standardschrift. Das geht, sieht aber weniger nach 1975 aus.

### 2. Holen und starten

```sh
git clone https://github.com/alexander-graf/poppy-flip-clock.git ~/.local/share/poppy-flip-clock
~/.local/share/poppy-flip-clock/poppy.py
```

Wer conda oder pyenv benutzt und die Meldung bekommt, dass `gi` fehlt, startet mit dem Python des Systems: `/usr/bin/python3 poppy.py`.

### Automatisch starten

GNOME und die meisten anderen Desktops:

```sh
mkdir -p ~/.config/autostart
cat > ~/.config/autostart/poppy.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Poppy
Exec=$HOME/.local/share/poppy-flip-clock/poppy.py
EOF
```

Hyprland (`hyprland.conf`):

```ini
exec-once = ~/.local/share/poppy-flip-clock/poppy.py
```

Hyprland (`hyprland.lua`):

```lua
hl.on("hyprland.start", function()
    hl.exec_cmd("~/.local/share/poppy-flip-clock/poppy.py")
end)
```

sway (`~/.config/sway/config`):

```
exec ~/.local/share/poppy-flip-clock/poppy.py
```

## Benutzen

```sh
./poppy.py                              # oben rechts
./poppy.py --monitor DP-1               # auf diesem Monitor
./poppy.py --rechts 400 --oben 14       # Abstand vom Rand in Pixeln
./poppy.py --breite 500                 # kleiner, alles skaliert mit
./poppy.py --hell 0.8                   # Gehäuse dunkler, Ziffern und Nadel bleiben hell
./poppy.py --ruhig                      # nur die Uhr bewegt sich
./poppy.py --bild x.png --zeit 17:12    # stattdessen ein Bild schreiben

pkill -USR1 -f poppy.py                 # jetzt sofort am Radio drehen
pkill -f poppy.py                       # beenden
```

Unter Wayland fragt `--monitor` die Namen bei `hyprctl`, `swaymsg` oder `wlr-randr` ab, eines davon muss also installiert sein.

Wie oft sich das Radio bewegt, steht in `PAUSE` oben in `poppy.py`.

## Tests

```sh
python3 tests/radio.py       # 5000 Radiobewegungen, ohne Bildschirm
tests/ubuntu.sh 24.04        # die Paketliste von oben auf frischem Ubuntu, in Mutter und sway (Docker)
python3 werkzeuge/demo.py    # Bilder dieser README neu bauen (ffmpeg)
```

## Lizenz

[MIT](LICENSE). Ein Fanprojekt ohne Verbindung zum Hersteller des Originals oder zum Inhaber der Marke Poppy.

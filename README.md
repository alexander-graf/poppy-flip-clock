<div align="center">

# poppy-flip-clock

**A 1975 flip clock radio on your Linux desktop. The flaps really fall.**

🇺🇸 English · [🇩🇪 Deutsch](README.de.md)

![Demo](bilder/demo.gif)

</div>

This is the **Poppy DR-216**, a German-market digital clock radio from the seventies, redrawn as a desktop widget. It sits on your wallpaper, below all windows, and clicks go straight through.

- **Every minute** a flap drops, with perspective and shadow. On the hour, both do.
- **Every few minutes** the radio has a mind of its own: the needle hunts for another station, overshoots a little and settles. The MW/FM and buzzer/radio buttons latch, the volume slider moves, the on/off/auto switch changes.
- The neon lamp between the flaps glows, as it should.

Everything is drawn in code (cairo). No image files, no build step, nothing to compile. It makes no sound and plays no radio.

![Poppy DR-216](bilder/poppy.png)

## Will it run on my desktop?

| Desktop | |
|---|---|
| Hyprland on Gentoo | ✅ in daily use |
| sway on Ubuntu 22.04 and 24.04 | ✅ tested in containers |
| GNOME on Ubuntu 22.04 and 24.04, Wayland and X11 | ✅ tested in containers with Mutter, GNOME's window manager, not with a full GNOME session |
| other `wlr-layer-shell` compositors, other X11 desktops | should work, not tested |

Where `wlr-layer-shell` is missing, as in GNOME, the widget automatically becomes a desktop window through XWayland.

## Install

### 1. Packages

**Ubuntu**

```sh
sudo apt install git python3-gi python3-gi-cairo gir1.2-gtk-3.0 libgtk-layer-shell0 fonts-urw-base35
```

**Gentoo**

```sh
sudo emerge --ask --noreplace dev-python/pygobject dev-python/pycairo x11-libs/gtk+:3 gui-libs/gtk-layer-shell media-fonts/urw-fonts
```

On Gentoo, `x11-libs/gtk+` needs the `wayland` USE flag (and `X` for GNOME or X11), and `dev-python/pygobject` needs `cairo`.

The font is Nimbus Sans. Without it you get your default sans-serif, which works but looks less like 1975.

### 2. Get it and run it

```sh
git clone https://github.com/alexander-graf/poppy-flip-clock.git ~/.local/share/poppy-flip-clock
~/.local/share/poppy-flip-clock/poppy.py
```

If you use conda or pyenv and `gi` is not found, start it with the system Python: `/usr/bin/python3 poppy.py`.

### Start automatically

GNOME and most other desktops:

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

## Usage

```sh
./poppy.py                              # top right
./poppy.py --monitor DP-1               # on this monitor
./poppy.py --right 400 --top 14         # distance from the edges in px
./poppy.py --width 500                  # smaller; everything scales
./poppy.py --brightness 0.8             # dim the case; digits and needle stay bright
./poppy.py --quiet                      # only the clock moves
./poppy.py --image x.png --time 17:12   # write a picture instead

pkill -USR1 -f poppy.py                 # fiddle with the radio right now
pkill -f poppy.py                       # quit
```

On Wayland, `--monitor` asks `hyprctl`, `swaymsg` or `wlr-randr` for the names, so one of them has to be installed.

How often the radio moves is set by `PAUSE` at the top of `poppy.py`.

## Tests

```sh
python3 tests/radio.py       # 5000 radio moves, no display needed
tests/ubuntu.sh 24.04        # the package list above on a clean Ubuntu, in Mutter and sway (Docker)
python3 werkzeuge/demo.py    # rebuild the pictures in this README (ffmpeg)
```

The code speaks German, but it is one short file.

## License

[MIT](LICENSE). A fan project, not connected to the maker of the original radio or the owner of the Poppy brand.

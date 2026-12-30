#!/bin/sh
# Paketliste der README auf frischem Ubuntu, dann drei Umgebungen gleichzeitig (Docker):
# Mutter/X11, Mutter/Wayland (das ist GNOME), sway.
# The README package list on a clean Ubuntu, then three environments in parallel.
# tests/ubuntu.sh [24.04] [Ordner für Bilder / output folder]
set -e
hier=$(cd "$(dirname "$0")/.." && pwd)
v=${1:-24.04}
aus=${2:-$(mktemp -d)}; mkdir -p "$aus"; aus=$(realpath "$aus")
docker build -q 2>/dev/null -t "poppy-test:$v" - <<EOF >/dev/null
FROM ubuntu:$v
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get -qq update && apt-get -qq install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 libgtk-layer-shell0 fonts-urw-base35
RUN apt-get -qq install -y --no-install-recommends mutter xvfb xwayland dbus-x11 x11-utils x11-apps imagemagick sway grim procps
EOF
lauf() {
    docker run --rm -i -v "$hier:/w:ro" -v "$aus:/aus" -e V="$v" "poppy-test:$v" bash -s "$1" > "$aus/$v-$1.log" 2>&1 <<'INNEN'
set -e
export XDG_RUNTIME_DIR=/tmp/rt; mkdir -m 700 $XDG_RUNTIME_DIR
mkdir -p -m 1777 /tmp/.X11-unix
warte() { for _ in $(seq 100); do eval "$1" >/dev/null 2>&1 && return; sleep .1; done; echo "Zeit abgelaufen: $1"; exit 1; }
start() { /w/poppy.py & p=$!; sleep 2; kill -USR1 $p; sleep 2; kill -0 $p; }
case $1 in
x11)
    export DISPLAY=:9
    Xvfb :9 -screen 0 1920x1080x24 & warte xdpyinfo
    dbus-run-session mutter --x11 & warte 'xprop -root _NET_SUPPORTING_WM_CHECK | grep window'
    xclock -geometry 300x300+1300+100 &
    start; xwininfo -root -tree | grep 760x365; import -window root /aus/$V-x11.png ;;
gnome)
    dbus-run-session mutter --wayland --headless --virtual-monitor 1920x1080 --wayland-display wl-gnome &
    warte 'ls $XDG_RUNTIME_DIR/wl-gnome /tmp/.X11-unix/X* $XDG_RUNTIME_DIR/.mutter-Xwaylandauth*'
    export WAYLAND_DISPLAY=wl-gnome DISPLAY=:0 XAUTHORITY=$(ls $XDG_RUNTIME_DIR/.mutter-Xwaylandauth*)
    start; xwininfo -root -tree | grep 760x365 ;;
sway)
    export WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman
    echo 'output * resolution 1920x1080' > /tmp/c
    chown 1000 $XDG_RUNTIME_DIR                         # altes sway startet nicht als root
    setpriv --reuid=1000 --regid=1000 --clear-groups sway --unsupported-gpu -c /tmp/c & warte 'ls $XDG_RUNTIME_DIR/wayland-1'
    export WAYLAND_DISPLAY=wayland-1
    start; grim /aus/$V-sway.png ;;
esac
echo BESTANDEN
INNEN
}
for t in x11 gnome sway; do lauf $t & done
wait
schlecht=0
for t in x11 gnome sway; do
    if grep -q BESTANDEN "$aus/$v-$t.log"; then echo "$v $t: OK"; else echo "$v $t: FEHLER"; tail -15 "$aus/$v-$t.log"; schlecht=1; fi
done
exit $schlecht

#!/bin/bash
# ScoreBoxTicker on a Raspberry Pi 3B+: one command on a fresh Raspberry Pi OS Lite, 64-bit (Bookworm or Trixie):
#
#   curl -sSL https://raw.githubusercontent.com/callis11/ticker-mini/main/pi/install.sh | sudo bash
#
# It can be run again at any time (after "sudo sbt unlock").  Add options after "bash -s --":
#   --no-lock     leave the card writable at the end (for trying things out)
#   --wires       no single bonnet: the panel is on jumper wires (pi/README.md) or a Triple Bonnet
#   --power-ok    install even though the Pi says its power is low (it may stop part way)
#   --keep-wifi   leave the Wi-Fi you typed into Raspberry Pi Imager on the card itself
set -euo pipefail

main() {
APP=/opt/scoreboxticker
DATA=/var/lib/scoreboxticker
FW=/boot/firmware
LIB=/opt/rpi-rgb-led-matrix
REPO=https://github.com/callis11/ticker-mini.git
LOCK=1 KEEPWIFI=0 WIRES=0 POWEROK=0
for a in "$@"; do
    case "$a" in --no-lock) LOCK=0 ;; --keep-wifi) KEEPWIFI=1 ;; --wires) WIRES=1 ;; --power-ok) POWEROK=1 ;; *) echo "unknown option $a"; exit 2 ;; esac
done
step() { echo; echo "=== $*"; }
stop() { echo; echo "STOPPED: $*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || stop "start it with sudo"
[ -f "$FW/config.txt" ] && [ -f "$FW/cmdline.txt" ] || stop "this does not look like Raspberry Pi OS Bookworm or Trixie (no $FW/config.txt)"
grep -q "overlayroot=tmpfs" "$FW/cmdline.txt" && [ "$(findmnt -no FSTYPE /)" = overlay ] && stop "the card is read-only. Run  sudo sbt unlock  first, then this again after it restarts"
. /etc/os-release
case "${VERSION_CODENAME:-}" in bookworm|trixie) ;; *) echo "NOTE: made for Bookworm and Trixie; this is ${VERSION_CODENAME:-unknown}. Carrying on." ;; esac
# Bit 0: the voltage is too low at this moment.  Building the LED library works the Pi hard, and a dip can spoil the card.
T=$(vcgencmd get_throttled 2>/dev/null | sed -n 's/^throttled=//p') || true
if [ "$POWEROK" = 0 ] && [ -n "$T" ] && [ $((T & 1)) = 1 ]; then
    stop "the Pi's power is low right now ($T). Use a shorter, thicker cable or a Raspberry Pi power supply, then run this again"
fi
[ "$(uname -m)" = aarch64 ] || echo "NOTE: made for the 64-bit version. Carrying on."
systemctl is-active -q NetworkManager || stop "NetworkManager is not running (it is on every current image)"

step "1 of 7: programs it needs (a few minutes)"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git build-essential python3-dev python3-venv python3-setuptools python3-pil cython3 dnsmasq-base e2fsprogs tzdata

step "2 of 7: the ticker program"
SRC=$(mktemp -d)
git clone --depth 1 "$REPO" "$SRC/r"
[ -f "$SRC/r/pi/ticker_pi.py" ] || stop "could not get the program from GitHub"
systemctl stop scoreboxticker 2>/dev/null || true
mkdir -p "$APP"
rm -rf "$APP/pi" "$APP/board"
mkdir -p "$APP/board"
cp -r "$SRC/r/pi" "$APP/pi"
rm -rf "$APP/pi/test"
cp "$SRC"/r/board/{trivia.txt,history.txt,icon.png,h8.fnt,h10.fnt,h12.fnt,h14.fnt} "$APP/board/"
rm -rf "$SRC"
[ -x "$APP/env/bin/python3" ] || python3 -m venv --system-site-packages "$APP/env"
PY="$APP/env/bin/python3"

step "3 of 7: the LED panel library (about 10 minutes on a Pi 3)"
have_lib() { (cd / && "$PY" -c "from rgbmatrix import RGBMatrix, RGBMatrixOptions") 2>/dev/null; }
if ! have_lib; then
    [ -d "$LIB/.git" ] || git clone --depth 1 https://github.com/hzeller/rpi-rgb-led-matrix.git "$LIB"
    # The library has changed how its Python part is built over the years: try each way until one works.
    export PATH="$APP/env/bin:$PATH"
    { make -C "$LIB" build-python PYTHON="$PY" CYTHON="$(command -v cython3)" && make -C "$LIB" install-python PYTHON="$PY"; } || true
    have_lib || "$PY" -m pip install "$LIB" || true
    have_lib || "$PY" -m pip install "$LIB/bindings/python" || true
    have_lib || stop "the LED library would not build. Send Claude the last 30 lines above."
fi
echo "LED library: ok"

step "4 of 7: Pi settings (sound off, one processor core kept for the panels, watchdog)"
[ -f "$FW/config.txt.before-sbt" ] || cp "$FW/config.txt" "$FW/config.txt.before-sbt"
[ -f "$FW/cmdline.txt.before-sbt" ] || cp "$FW/cmdline.txt" "$FW/cmdline.txt.before-sbt"
sed -i '/^# ScoreBoxTicker$/,/^# end ScoreBoxTicker$/d; s/^dtparam=audio=on/#&/' "$FW/config.txt"
printf '%s\n' '# ScoreBoxTicker' '[all]' 'dtparam=audio=off' 'dtparam=watchdog=on' 'disable_splash=1' '# end ScoreBoxTicker' >> "$FW/config.txt"
echo "blacklist snd_bcm2835" > /etc/modprobe.d/blacklist-rgb-matrix.conf
grep -q "isolcpus=3" "$FW/cmdline.txt" || sed -i '1s/[[:space:]]*$/ isolcpus=3/' "$FW/cmdline.txt"
mkdir -p /etc/systemd/system.conf.d /etc/systemd/journald.conf.d /etc/NetworkManager/dnsmasq-shared.d
printf '[Manager]\nRuntimeWatchdogSec=14\n' > /etc/systemd/system.conf.d/scoreboxticker.conf
printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\n' > /etc/systemd/journald.conf.d/scoreboxticker.conf
# on the setup network every web address leads to the setup page, so phones open it by themselves
echo "address=/#/192.168.4.1" > /etc/NetworkManager/dnsmasq-shared.d/scoreboxticker.conf
for s in bluetooth hciuart ModemManager triggerhappy dphys-swapfile apt-daily.timer apt-daily-upgrade.timer man-db.timer; do
    systemctl disable --now "$s" >/dev/null 2>&1 || true
done
raspi-config nonint do_wifi_country "$(raspi-config nonint get_wifi_country 2>/dev/null | grep -E '^[A-Z]{2}$' || echo US)" || true
rfkill unblock wifi 2>/dev/null || true

step "5 of 7: the small writable part of the card"
if [ ! -s "$FW/scoreboxticker.img" ]; then
    FREE=$(df -Pm "$FW" | awk 'NR==2{print $4}')
    [ "$FREE" -ge 160 ] || stop "only $FREE MB free on the boot partition; 160 are needed"
fi
install -m 755 "$APP/pi/sbt" /usr/local/bin/sbt
cp "$APP"/pi/scoreboxticker.service "$APP"/pi/scoreboxticker-data.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable scoreboxticker-data scoreboxticker
systemctl start scoreboxticker-data
mountpoint -q "$DATA" || stop "the writable part could not be opened: journalctl -u scoreboxticker-data"

SLOW=2; grep -q "Raspberry Pi 4" /proc/device-tree/model 2>/dev/null && SLOW=4
SBT_DATA="$DATA" WIRES="$WIRES" SLOW="$SLOW" "$PY" - <<'PYEND'
import os, sys
sys.path.insert(0, "/opt/scoreboxticker/pi")
import ticker_pi
c = ticker_pi.load_cfg()
c["slowdown"] = max(c["slowdown"], int(os.environ["SLOW"]))
c["mapping"] = "regular" if os.environ["WIRES"] == "1" else "auto" if c["mapping"] == "regular" else c["mapping"]
ticker_pi.save_cfg(c)
PYEND

step "6 of 7: Wi-Fi"
# The Wi-Fi from Raspberry Pi Imager moves to the writable part, so "Move to a new Wi-Fi" and "Erase everything" on the
# phone page really forget it before the ticker goes to a friend.
if [ "$KEEPWIFI" = 0 ]; then
    CON=$(nmcli -t -f UUID,TYPE connection show --active | awk -F: '$2 ~ /wireless/{print $1; exit}')
    if [ -n "$CON" ]; then
        SSID=$(nmcli -e no -g 802-11-wireless.ssid connection show "$CON")
        PSK=$(nmcli -e no -s -g 802-11-wireless-security.psk connection show "$CON" || true)
        if SBT_DATA="$DATA" SSID="$SSID" PSK="$PSK" "$PY" - <<'PYEND'
import os, sys
sys.path.insert(0, "/opt/scoreboxticker/pi")
import ticker_pi, tp_net
c = ticker_pi.load_cfg()
c["ssid"], c["pw"] = os.environ["SSID"], os.environ["PSK"]
ticker_pi.save_cfg(c)
tp_net.save_home(ticker_pi.DATA, c["ssid"], c["pw"])
PYEND
        then
            for f in /etc/NetworkManager/system-connections/*.nmconnection; do
                [ -f "$f" ] && grep -q "^type=wifi" "$f" && rm -f "$f"
            done
            # Trixie: Imager's Wi-Fi comes by way of cloud-init and netplan, which would keep bringing it back
            for f in /etc/netplan/*.yaml "$FW/network-config"; do
                if [ -f "$f" ] && grep -q "^[[:space:]]*wifis:" "$f"; then rm -f "$f"; fi
            done
            if [ -d /etc/cloud ]; then touch /etc/cloud/cloud-init.disabled; fi
            echo "Wi-Fi \"$SSID\" kept in the ticker's own settings"
        fi
    else
        echo "No Wi-Fi in use now (a cable?): the ticker will open its setup network when there is no cable."
    fi
fi
"$PY" -m compileall -q "$APP/pi" || true

step "7 of 7: locking the card"
if [ "$LOCK" = 1 ]; then
    raspi-config nonint enable_overlayfs || stop "could not switch the card to read-only. The ticker works; to try again: sudo sbt lock"
    grep -q "overlay" "$FW/cmdline.txt" || echo "NOTE: the read-only setting did not show up in cmdline.txt; check with: findmnt /"
    echo "From the next start the card is read-only: safe to unplug at any time."
else
    echo "Left writable (--no-lock). Lock it before giving it away: sudo sbt lock"
fi
sync
echo
echo "DONE. Restarting in 10 seconds. The panels should light up about a minute after that,"
echo "and show a QR code for the phone page. (Ctrl-C to stop the restart.)"
sleep 10
reboot
}
main "$@"

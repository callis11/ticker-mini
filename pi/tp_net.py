"""ScoreBoxTicker (Raspberry Pi) - Wi-Fi, through NetworkManager's nmcli.

The home Wi-Fi is kept as a NetworkManager profile on the small writable part of the card (DATA/nm).  The service
scoreboxticker-data puts it in place before NetworkManager starts, so the Pi joins by itself even if the ticker
program has a problem.  With no Wi-Fi it knows, the ticker makes its own open network with the setup page on it.
"""
import os
import re
import shutil
import socket
import subprocess
import uuid

AP_IP = "192.168.4.1"
SETUP = "sbt-setup"
HOME = "sbt-home"
RUN = os.environ.get("SBT_NM_RUN", "/run/NetworkManager/system-connections")
SIM = shutil.which("nmcli") is None            # a desk computer: whatever network it has is used as it is


def run(*a, timeout=30):
    """(worked, output) of an nmcli command."""
    if SIM:
        return False, ""
    try:
        p = subprocess.run(("nmcli",) + a, capture_output=True, text=True, timeout=timeout)
        if p.returncode:
            print("nmcli", a[0], a[1] if len(a) > 1 else "", "->", (p.stderr or p.stdout).strip()[:200])
        return p.returncode == 0, p.stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        print("nmcli", a[0], repr(e)[:80])
        return False, ""


def split(line):
    """One line of nmcli -t output: fields split at ':', with '\\:' meaning a real colon."""
    return [re.sub(r"\\(.)", r"\1", x) for x in re.split(r"(?<!\\):", line)]


def ip():
    """This device's address on the home network, or None (the ticker's own setup network does not count)."""
    if SIM:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"
        finally:
            s.close()
    ok, out = run("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")
    for line in out.splitlines():
        f = split(line)
        if len(f) >= 4 and f[1] in ("wifi", "ethernet") and f[2].startswith("connected") and f[3] != SETUP:
            ok, a = run("-g", "IP4.ADDRESS", "device", "show", f[0])
            m = re.search(r"\d+\.\d+\.\d+\.\d+", a)
            if m:
                return m.group(0)
    return None


def scan():
    """Names of the Wi-Fi networks nearby, strongest first."""
    ok, out = run("-t", "-f", "SIGNAL,SSID", "device", "wifi", "list", "--rescan", "yes", timeout=40)
    best = {}
    for line in out.splitlines():
        f = split(line)
        if len(f) >= 2 and f[1].strip() and f[1] != "--" and f[0].isdigit():
            best[f[1]] = max(best.get(f[1], 0), int(f[0]))
    return sorted(best, key=lambda s: -best[s])[:30]


def _esc(s):
    """A value the way NetworkManager's settings files want it."""
    s = s.replace("\\", "\\\\").replace("\n", "").replace("\r", "").replace("\t", "\\t")
    if s.startswith(" "):
        s = "\\s" + s[1:]
    if s.endswith(" "):
        s = s[:-1] + "\\s"
    return s


def profile(ssid, pw):
    t = ["[connection]", "id=" + HOME, "uuid=" + str(uuid.uuid5(uuid.NAMESPACE_DNS, "sbt-" + ssid)), "type=wifi",
         "autoconnect=true", "autoconnect-retries=0", "", "[wifi]", "mode=infrastructure",
         "ssid=" + "".join("%d;" % b for b in ssid.encode()), "hidden=true", "powersave=2", ""]
    if pw:
        t += ["[wifi-security]", "key-mgmt=wpa-psk", "psk=" + _esc(pw), ""]
    return "\n".join(t + ["[ipv4]", "method=auto", "", "[ipv6]", "method=auto", ""])


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def save_home(data, ssid, pw):
    """Remember the home Wi-Fi (on the writable part of the card)."""
    text = profile(ssid, pw)
    path = os.path.join(data, "nm", HOME + ".nmconnection")
    try:
        with open(path) as f:
            if f.read() == text:
                return
    except OSError:
        pass
    _write(path, text)


def join(data):
    """Put the saved home Wi-Fi to use right away."""
    src = os.path.join(data, "nm", HOME + ".nmconnection")
    if SIM or not os.path.exists(src):
        return
    with open(src) as f:
        text = f.read()
    dst = os.path.join(RUN, HOME + ".nmconnection")
    try:
        same = open(dst).read() == text
    except OSError:
        same = False
    if not same:
        _write(dst, text)
        run("connection", "load", dst)
    run("connection", "up", HOME, timeout=45)


def _gone(p):
    try:
        os.remove(p)
    except OSError:
        pass


def _syncdir(p):
    try:
        fd = os.open(p, os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:
        pass


def forget_home(data):
    """The ticker's own home network, gone from the card, from NetworkManager and from the air."""
    _gone(os.path.join(data, "nm", HOME + ".nmconnection"))
    _syncdir(os.path.join(data, "nm"))       # on the card now, even if the plug is pulled a second later
    _gone(os.path.join(RUN, HOME + ".nmconnection"))
    if SIM:
        return
    ok, out = run("-t", "-f", "NAME", "connection", "show")
    if HOME in [split(x)[0] for x in out.splitlines()]:
        run("connection", "delete", HOME)


def forget(data):
    """Forget every home Wi-Fi."""
    forget_home(data)
    ok, out = run("-t", "-f", "UUID,TYPE,NAME", "connection", "show")
    for line in out.splitlines():
        f = split(line)
        if len(f) >= 3 and "wireless" in f[1] and f[2] != SETUP:
            run("connection", "delete", "uuid", f[0])


def hotspot(name, pw=""):
    """The ticker's own network for setting it up.  NetworkManager hands out addresses; install.sh's
    dnsmasq-shared.d file sends every web address to the setup page, so it pops up by itself."""
    stop_hotspot()
    a = ["connection", "add", "type", "wifi", "ifname", "wlan0", "con-name", SETUP, "autoconnect", "no", "save", "no", "ssid", name,
         "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg", "802-11-wireless.channel", "6", "802-11-wireless.powersave", "2",
         "ipv4.method", "shared", "ipv4.addresses", AP_IP + "/24", "ipv6.method", "disabled"]
    if pw:
        a += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.proto", "rsn", "wifi-sec.pairwise", "ccmp", "wifi-sec.psk", pw]
    ok, _ = run(*a)
    if ok:
        ok, _ = run("connection", "up", SETUP, timeout=45)
    return ok or SIM


def stop_hotspot():
    if SIM:
        return
    ok, out = run("-t", "-f", "NAME", "connection", "show")
    if SETUP in [split(x)[0] for x in out.splitlines()]:
        run("connection", "delete", SETUP)

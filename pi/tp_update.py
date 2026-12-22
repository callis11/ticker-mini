"""ScoreBoxTicker (Raspberry Pi) - updates over Wi-Fi, from GitHub.

The same scheme as the small board (board/tk_update.py): nothing is installed unless the list of files
(pi/release/manifest.json) carries a signature made with Andrew's private key, which never leaves his laptop.  The
ticker holds only the public half.  Every file is then checked against its size and SHA-256 fingerprint in that list.

Each version lives in its own folder, DATA/app/<version>/, laid out like the repository.  DATA/app/current names the
one to run and counts its starts; boot.py (never updated) goes back to the one before if a new one will not start.
"""
import hashlib
import json
import os
import re
import shutil

import tp_data

HOST = "raw.githubusercontent.com"
REPO = "/callis11/ticker-mini/"
N = int("a0f9ba482701c2a82fdaf2fe51aae05499f08c9ae9c54402424723aa6ef5e8c10fe98c07af3dd5aa5a5154b734a02c3b6372cca965332dd0249a79dd9da7a5d7dffa52ca6920e5c010d9c7e36024971b0a793300883c16828edd64a5c4ec59a6e08652a290bcdd489959bf80246a285fcc684e2aa2a61084a49ea3940dda169c3e1388069a3fc619362498e22473fdc6e8a887325bdf878d74ca3fb9340852e51e63a0c1ee486c812cea0591bb91ed04f499cf6aec0caf19607d95f02e7af2c05f9da1104c221d9a927b605b0b1700ac2be328173e3182bfe9aed7be8c53c70b80441bec6d1646cdb6863af9184bb0803fd6ea705277b7bf54ea7a74e28c6807", 16)
E = 65537
DIGEST = bytes.fromhex("3031300d060960864801650304020105000420")
NAME = re.compile(r"^(pi|board)/([A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*$")
MUST = ("pi/ticker_pi.py", "pi/tp_data.py", "pi/tp_draw.py", "pi/tp_screens.py", "pi/tp_web.py", "pi/tp_net.py",
        "pi/tp_update.py", "pi/page.html", "pi/setup.html", "board/trivia.txt", "board/h8.fnt", "board/h10.fnt", "board/h12.fnt", "board/h14.fnt")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the folder with pi/ and board/ in it


def vnum(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def signed(msg, sig_hex):
    """True if sig_hex is Andrew's RSA signature (PKCS#1 v1.5, SHA-256) of msg."""
    try:
        sig = bytes.fromhex(sig_hex.strip())
    except (ValueError, TypeError):
        return False
    if len(sig) != 256:
        return False
    em = pow(int.from_bytes(sig, "big"), E, N).to_bytes(256, "big")
    return em == b"\x00\x01" + b"\xff" * (256 - 3 - len(DIGEST) - 32) + b"\x00" + DIGEST + hashlib.sha256(msg).digest()


def _write(path, data):
    with open(path + ".new", "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)
    _syncdir(os.path.dirname(path))


def _syncdir(p):
    try:
        fd = os.open(p, os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:
        pass


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def current(data):
    """{"v": version, "trial": starts so far (-1 = proven), "prev": version before} or None."""
    try:
        c = json.loads(_read(os.path.join(data, "app", "current")))
        return c if re.match(r"^[0-9.]+$", str(c["v"])) else None
    except (ValueError, KeyError, TypeError):
        return None


def confirm(data, version):
    """This version has run for two minutes: it is a keeper.  Older ones are cleared away."""
    c = current(data)
    if not c or c["v"] != version or c.get("trial", -1) < 0:
        return
    _write(os.path.join(data, "app", "current"), json.dumps({"v": c["v"], "trial": -1}).encode())
    for n in os.listdir(os.path.join(data, "app")):
        if n not in (c["v"], "current", "skip"):
            shutil.rmtree(os.path.join(data, "app", n), ignore_errors=True)


def check(data, version, say=lambda t: None, fetch=None):
    """Look for a newer signed version and put it in place.  Gives back (note for the phone page, installed?)."""
    fetch = fetch or (lambda p: tp_data.get(HOST, REPO + p, timeout=60))
    try:
        m = fetch("main/pi/release/manifest.json")
        s = fetch("main/pi/release/manifest.sig")
    except tp_data.NetError as e:
        return ("no update has been published yet" if str(e).startswith("404") else "could not reach GitHub (%s)" % e), False
    if len(m) > 100_000 or not signed(m, s.decode("ascii", "replace")):
        return "REFUSED: the update is not signed by your key", False
    try:
        man = json.loads(m)
        v, commit, files = str(man["v"]), str(man["commit"]), dict(man["files"])
    except (ValueError, KeyError, TypeError):
        return "update list unreadable", False
    if man.get("kind") != "pi":                          # signed, but meant for the small board
        return "REFUSED: that update is not for this kind of ticker", False
    if vnum(v) <= vnum(version):
        return "up to date", False
    if not re.match(r"^[0-9.]+$", v) or not re.match(r"^[0-9a-f]{6,40}$", commit):
        return "update list unreadable", False
    app = os.path.join(data, "app")
    if v in _read(os.path.join(app, "skip")).split():
        return "version %s did not start before, so it is skipped" % v, False
    if any(not NAME.match(n) for n in files) or any(n not in files for n in MUST):
        return "REFUSED: odd file list in the update", False
    if sum(x[0] for x in files.values()) > 20_000_000:
        return "REFUSED: the update is too big", False
    say("installing version " + v)
    tmp, dst = os.path.join(app, "part"), os.path.join(app, v)
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        for name, (size, sha) in files.items():
            old = os.path.join(HERE, name)
            b = None
            if os.path.exists(old):                      # unchanged files are copied, not downloaded again
                with open(old, "rb") as f:
                    b = f.read()
                if hashlib.sha256(b).hexdigest() != sha:
                    b = None
            if b is None:
                b = fetch(commit + "/" + name)
            if len(b) != size or hashlib.sha256(b).hexdigest() != sha:
                return "REFUSED: %s did not match its fingerprint" % name, False
            p = os.path.join(tmp, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b)
                f.flush()
                os.fsync(f.fileno())
        shutil.rmtree(dst, ignore_errors=True)
        os.rename(tmp, dst)
        _syncdir(app)
        old = current(data)
        _write(os.path.join(app, "current"), json.dumps({"v": v, "trial": 0, "prev": old["v"] if old else ""}).encode())
        return "installed %s, restarting" % v, True
    except (tp_data.NetError, OSError) as e:
        return "download stopped, will try again (%s)" % str(e)[:60], False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

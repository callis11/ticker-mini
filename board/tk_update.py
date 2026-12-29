# Ticker Mini - updates over Wi-Fi, from GitHub.
#
# Safety: the ticker only reaches out (nothing can connect in), and it installs nothing unless the list of files
# (release/manifest.json) carries a signature made with the owner's private key, which never leaves the owner's
# computer. The ticker holds only the public half below, which can check a signature but cannot make one. Every
# file is then checked against the size and SHA-256 fingerprint in that signed list, so a changed file, a
# tampered download or a look-alike server is refused. boot.py/tk_boot.py put the old version back if a new
# one will not start.
import binascii
import gc
import asyncio
import hashlib
import json
import os

import tk_net
import tk_boot

HOST = "raw.githubusercontent.com"
REPO = "/callis11/ticker-mini/"
N = int("a0f9ba482701c2a82fdaf2fe51aae05499f08c9ae9c54402424723aa6ef5e8c10fe98c07af3dd5aa5a5154b734a02c3b6372cca965332dd0249a79dd9da7a5d7dffa52ca6920e5c010d9c7e36024971b0a793300883c16828edd64a5c4ec59a6e08652a290bcdd489959bf80246a285fcc684e2aa2a61084a49ea3940dda169c3e1388069a3fc619362498e22473fdc6e8a887325bdf878d74ca3fb9340852e51e63a0c1ee486c812cea0591bb91ed04f499cf6aec0caf19607d95f02e7af2c05f9da1104c221d9a927b605b0b1700ac2be328173e3182bfe9aed7be8c53c70b80441bec6d1646cdb6863af9184bb0803fd6ea705277b7bf54ea7a74e28c6807", 16)
E = 65537
DIGEST = binascii.unhexlify("3031300d060960864801650304020105000420")   # "this is a SHA-256 fingerprint"
NEVER = ("boot.py", "tk_boot.py", "config.json")                       # an update never replaces these


def vnum(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def signed(msg, sig_hex):
    """True if sig_hex is the owner's RSA signature (PKCS#1 v1.5, SHA-256) of msg."""
    try:
        sig = binascii.unhexlify(sig_hex.strip())
    except (ValueError, TypeError):
        return False
    if len(sig) != 256:
        return False
    m = pow(int.from_bytes(sig, "big"), E, N)
    em = m.to_bytes(256, "big")
    h = hashlib.sha256(msg).digest()
    want = b"\x00\x01" + b"\xff" * (256 - 3 - len(DIGEST) - 32) + b"\x00" + DIGEST + h
    return em == want


def _skip():
    try:
        with open("upd_skip") as f:
            return f.read().strip()
    except OSError:
        return ""


async def check(app, version):
    """Look for a newer signed version and install it. Returns a short note for the phone page.
    On success the ticker restarts and never returns here."""
    if hasattr(app, "g"):
        app.g.lgs = {}                               # free the logo pictures while checking
    m = s = None
    for tries in range(3):                           # a busy moment (memory, Wi-Fi) is common: try 3 times
        gc.collect()
        m = await tk_net.get_small(HOST, REPO + "main/release/manifest.json", True, 0, 8000)
        s = await tk_net.get_small(HOST, REPO + "main/release/manifest.sig", True, 0, 1200) if m else None
        if m and s:
            break
        await asyncio.sleep(10)
    if not m or not s:
        why = tk_net.errors[-1] if tk_net.errors else ""
        return "could not reach GitHub" + (" (" + why + ")" if why else "")
    if not signed(m, s.decode()):
        return "REFUSED: the update is not signed by your key"
    try:
        man = json.loads(m)
        v = str(man["v"])
        commit = str(man["commit"])
        files = man["files"]
    except (ValueError, KeyError, TypeError):
        return "update list unreadable"
    if vnum(v) <= vnum(version):
        return "up to date"
    if v == _skip():
        return "version %s did not start before, so it is skipped" % v
    for name in files:
        if "/" in name or name in NEVER:
            return "REFUSED: odd file name in the update"
    if hasattr(app, "msg"):                          # on the ticker while the files come down
        app.msg = [("UPDATING TO", (255, 185, 40), False), ("VERSION " + v, (255, 255, 255), False)]
        app.msg_until = 0
    if hasattr(app, "upd_state"):
        app.upd_state = "installing version " + v + "..."
    try:
        os.mkdir("upd")
    except OSError:
        pass
    _clean()                                         # anything a stopped download left behind
    make_room(app, files)
    for name, (size, sha) in files.items():         # download everything first; nothing changes until all check out
        h = hashlib.sha256()
        got = [0]
        with open("upd/" + name, "wb") as f:
            def put(d):
                f.write(d)
                h.update(d)
                got[0] += len(d)
            st = await tk_net.get(HOST, REPO + commit + "/board/" + name, put, True, 0, 90)
        if st != 200 or got[0] != size or binascii.hexlify(h.digest()).decode() != sha:
            _clean()
            return ("REFUSED: %s did not match its fingerprint" % name) if st == 200 else "download stopped, will try again"
        gc.collect()
    install(files, v)
    app.upd_state = "installed %s, restarting" % v
    import machine
    machine.reset()


def make_room(app, files):
    """2.16: the new files are downloaded next to the old ones, so there has to be room for them.  If saved logos have
    used it up, enough of them go (they are fetched again when their teams next play).  True if any were cleared."""
    try:
        need = sum(files[n][0] for n in files) // 1024 + 120
        free = app.fs_free(True)
        if free is not None and free < need:
            return app.tidy_logos(need + 60) > 0
    except AttributeError:
        pass                                         # (a stand-in without storage, in the tests)
    except Exception as e:
        print("update: could not make room", repr(e))
    return False


def _clean():
    try:
        for n in os.listdir("upd"):
            os.remove("upd/" + n)
    except OSError:
        pass


def install(files, v):
    """Swap the checked files in. The old ones go to prev/ so tk_boot can put them back."""
    with open("upd_version", "w") as f:
        f.write(v)
    with open(tk_boot.TRIAL, "w") as f:               # written first, so a power cut part-way is still undone
        f.write("0")
    try:
        os.mkdir("prev")
    except OSError:
        pass
    for n in os.listdir("prev"):
        os.remove("prev/" + n)
    new = []
    for name in files:
        if tk_boot._exists(name):
            os.rename(name, "prev/" + name)
        else:
            new.append(name)
        os.rename("upd/" + name, name)
    with open("prev/_new", "w") as f:
        f.write(" ".join(new))

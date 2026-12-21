#!/usr/bin/env python3
"""ScoreBoxTicker (Raspberry Pi) - starts the ticker.  Never replaced by an update, so this safety net stays put.

Runs the version named in DATA/app/current.  A new version gets three starts to prove itself (it does after two
minutes of running); if it has not, the version before it runs again and the bad one is never tried again.
With nothing there, or anything odd, the copy put on the card by install.sh runs.
"""
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("SBT_DATA", "/var/lib/scoreboxticker")
APP = os.path.join(DATA, "app")
CUR = os.path.join(APP, "current")


def write(path, text):
    with open(path + ".new", "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def base_version():
    try:
        with open(os.path.join(BASE, "pi", "ticker_pi.py")) as f:
            m = re.search(r'^VERSION = "([0-9.]+)"', f.read(), re.M)
        return tuple(int(x) for x in m.group(1).split("."))
    except Exception:
        return (0,)


def main(v):
    return os.path.join(APP, v, "pi", "ticker_pi.py")


def pick():
    """The program to run."""
    base = os.path.join(BASE, "pi", "ticker_pi.py")
    try:
        with open(CUR) as f:
            c = json.load(f)
        v, trial, prev = str(c["v"]), int(c.get("trial", -1)), str(c.get("prev") or "")
        ok = re.compile(r"^[0-9.]*$")
        if not (v and ok.match(v) and ok.match(prev)):
            return base
        if trial >= 3 or not os.path.exists(main(v)):
            print("version", v, "would not start: going back to", prev or "the one on the card")
            with open(os.path.join(APP, "skip"), "a") as f:
                f.write(v + "\n")
            if prev and os.path.exists(main(prev)):
                write(CUR, json.dumps({"v": prev, "trial": -1}))
                return main(prev)
            os.remove(CUR)
            return base
        if tuple(int(x) for x in v.split(".") if x) < base_version():
            return base                                    # the card itself was set up again with something newer
        if trial >= 0:
            write(CUR, json.dumps({"v": v, "trial": trial + 1, "prev": prev}))
        return main(v)
    except Exception as e:
        if os.path.exists(CUR):
            print("odd update record:", repr(e))
        return base


if __name__ == "__main__":
    p = pick()
    print("starting", p, flush=True)
    os.execv(sys.executable, [sys.executable, "-u", p] + sys.argv[1:])

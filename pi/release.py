#!/usr/bin/env python3
"""Release the Pi version to every ScoreBoxTicker that has a Raspberry Pi in it, over Wi-Fi.

    python3 pi/release.py PATH/TO/ticker-release-key.pem          (the same key as tools/release.py)

Run it after pi/ is committed and pushed (raise VERSION in pi/ticker_pi.py first).  It writes pi/release/manifest.json
and manifest.sig; commit and push those and the tickers pick it up overnight, or from "Check for an update now".
The small Interstate boards have their own release (tools/release.py) and never see this one.
The private key never goes in this repository.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKIP = ("pi/boot.py", "pi/release.py", "pi/check.py")         # boot.py is the safety net and is never replaced; release.py is for the laptop
BOARD = ("board/trivia.txt", "board/history.txt", "board/icon.png", "board/h8.fnt", "board/h10.fnt", "board/h12.fnt", "board/h14.fnt")


def names(root=ROOT):
    out = [b for b in BOARD]
    for n in sorted(os.listdir(os.path.join(root, "pi"))):
        if os.path.isfile(os.path.join(root, "pi", n)) and n.endswith((".py", ".html", ".whl")) and "pi/" + n not in SKIP:
            out.append("pi/" + n)
    out += ["pi/fonts/" + n for n in sorted(os.listdir(os.path.join(root, "pi", "fonts")))]
    return out


def manifest(commit, version, root=ROOT):
    files = {}
    for n in names(root):
        with open(os.path.join(root, n), "rb") as f:
            b = f.read()
        files[n] = [len(b), hashlib.sha256(b).hexdigest()]
    return json.dumps({"kind": "pi", "v": version, "commit": commit, "files": files}, separators=(",", ":"), sort_keys=True).encode()


def sign(data, key_path):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    with open(key_path, "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    return key.sign(data, padding.PKCS1v15(), hashes.SHA256()).hex()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    g = ["git", "-C", ROOT]
    if subprocess.run(g + ["diff", "--quiet", "HEAD", "--", "pi", "board"]).returncode:
        sys.exit("pi/ or board/ has changes that are not committed: commit and push them first")
    new = subprocess.check_output(g + ["ls-files", "--others", "--exclude-standard", "pi"]).decode().strip()
    if new:
        sys.exit("these files are not committed yet:\n" + new)
    commit = subprocess.check_output(g + ["rev-parse", "HEAD"]).decode().strip()
    with open(os.path.join(HERE, "ticker_pi.py")) as f:
        version = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)
    data = manifest(commit, version)
    sig = sign(data, sys.argv[1])               # first: if the key is missing nothing is written
    sys.path.insert(0, HERE)
    import tp_update
    if not tp_update.signed(data, sig):
        sys.exit("that is not the key the tickers trust: nothing written")
    out = os.path.join(HERE, "release")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "manifest.json"), "wb") as f:
        f.write(data)
    with open(os.path.join(out, "manifest.sig"), "w") as f:
        f.write(sig)
    print("Pi release %s at %s: %d files signed" % (version, commit[:7], len(json.loads(data)["files"])))


if __name__ == "__main__":
    main()

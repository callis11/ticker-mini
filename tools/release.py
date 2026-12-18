#!/usr/bin/env python3
"""Release the current board/ files to every Ticker Mini, over Wi-Fi.

    python3 tools/release.py PATH/TO/ticker-release-key.pem

Run it after board/ is committed and pushed. It writes release/manifest.json (version, the commit, and each
file's size and SHA-256 fingerprint) and release/manifest.sig (the signature, made with the private key).
Commit and push release/ and the tickers pick it up overnight (or right away from "Check for an update now").
The private key never goes in this repository: without it nobody can make a release the tickers will accept.
"""
import hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEVER = ("boot.py", "tk_boot.py")          # the safety net is never replaced over Wi-Fi


def manifest(board, commit, version):
    files = {}
    for n in sorted(os.listdir(board)):
        p = os.path.join(board, n)
        if os.path.isfile(p) and n not in NEVER:
            b = open(p, "rb").read()
            files[n] = [len(b), hashlib.sha256(b).hexdigest()]
    return json.dumps({"v": version, "commit": commit, "files": files}, separators=(",", ":"), sort_keys=True).encode()


def sign(data, key_path):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    key = serialization.load_pem_private_key(open(key_path, "rb").read(), password=None)
    return key.sign(data, padding.PKCS1v15(), hashes.SHA256()).hex()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    board = os.path.join(ROOT, "board")
    if subprocess.run(["git", "-C", ROOT, "diff", "--quiet", "HEAD", "--", "board"]).returncode:
        sys.exit("board/ has changes that are not committed: commit and push them first")
    commit = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"]).decode().strip()
    version = re.search(r'VERSION = "([^"]+)"', open(os.path.join(board, "main.py")).read()).group(1)
    data = manifest(board, commit, version)
    out = os.path.join(ROOT, "release")
    os.makedirs(out, exist_ok=True)
    sig = sign(data, sys.argv[1])           # first: if the key is missing nothing is written, so a release
    open(os.path.join(out, "manifest.json"), "wb").write(data)     # already published is never left half-made
    open(os.path.join(out, "manifest.sig"), "w").write(sig)
    print("release %s at %s: %d files signed" % (version, commit[:7], len(json.loads(data)["files"])))


if __name__ == "__main__":
    main()

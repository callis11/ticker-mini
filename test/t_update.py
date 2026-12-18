# Updates over Wi-Fi: signed list checked, every file fingerprinted, old version put back if the new one fails.
# Runs in out/updwork against the stand-in server, which pretends to be GitHub (raw.githubusercontent.com).
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import asyncio
import tk_net, tk_update, tk_boot
tk_net.FORCE = ("127.0.0.1", 8765)
tk_update.N = int(open(RIG + "/out/rel/test_n.txt").read(), 16)      # the throwaway test key's public half
class App: upd_state = ""
app = App()
def which(name):
    with open(RIG + "/out/rel/which", "w") as f: f.write(name)
def read(n):
    try:
        with open(n) as f: return f.read()
    except OSError: return None
def check():
    try:
        return asyncio.run(tk_update.check(app, "1.13"))
    except SystemExit as e:
        return "RESTART (" + str(e) + ")"
before = read("trivia.txt")
which("old");      r = check(); print("older version on GitHub ->", r); assert r == "up to date"
which("forged");   r = check(); print("signed with someone else's key ->", r); assert r.startswith("REFUSED") and "signed" in r
which("tampered"); r = check(); print("file changed after signing ->", r); assert r.startswith("REFUSED") and "tk_hello.py" in r
assert read("trivia.txt") == before and read("tk_hello.py") is None, "nothing changed by refused updates"
which("ok");       r = check(); print("good signed update ->", r, "| state:", app.upd_state); assert r.startswith("RESTART")
assert read("tk_hello.py") == "SAID = 'hello from 9.9'\n" and read("trivia.txt").startswith("NFL|Updated")
assert read("prev/trivia.txt") == before and read(tk_boot.TRIAL) == "0" and read("upd_version") == "9.9"
print("installed: new file added, changed file swapped, old one kept in prev/, start counter at 0")
# the new version fails to start 3 times: the next start puts the old one back
with open(tk_boot.TRIAL, "w") as f: f.write("3")
try:
    tk_boot.start()
except SystemExit:
    pass
assert read("trivia.txt") == before and read("tk_hello.py") is None and read(tk_boot.TRIAL) is None
assert read("upd_skip") == "9.9"
print("3 failed starts: old version back, 9.9 remembered as bad")
r = check(); print("same bad version offered again ->", r); assert "skipped" in r
# a good install that runs fine: confirm() drops the kept old files
os.remove("upd_skip")
r = check(); assert r.startswith("RESTART")
tk_boot.confirm()
assert read(tk_boot.TRIAL) is None and os.listdir("prev") == [] and read("tk_hello.py")
print("new version ran fine: kept files dropped")
print("update checks passed")

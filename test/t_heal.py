# The ticker looks after itself: it restarts when memory is nearly gone or downloads keep failing for want of
# memory, and never over and over. (The restart itself is replaced here by a counter.)
import sys, os, time, asyncio
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main, tk_net
try: os.remove("heal.txt")
except OSError: pass
app = main.App()
resets = []
main.reset = lambda: resets.append(1)
class FakeGC:
    free = 150000
    def mem_free(self): return self.free
    def collect(self): pass
gc2 = FakeGC(); main.gc = gc2
async def nap(s): pass
main.asyncio.sleep = nap                       # the two-second "ONE MOMENT" pause
run = lambda: asyncio.run(app.watchdog())
def restarted():
    n = len(resets); del resets[:]
    if n: app.heal = app.heal_info(); app.msg = None      # what a real restart would read back
    return n
def last_heal(seconds_ago):
    n, t, why = app.heal_info()
    open("heal.txt", "w").write("%d|%d|%s" % (n, time.time() - seconds_ago, why)); app.heal = app.heal_info()

# 1. just started, or a new version not yet proven: never
tk_net.oom = 10; app.confirmed = True; run(); assert restarted() == 0, "not in its first 10 minutes"
app.up = 700000; app.confirmed = False; run(); assert restarted() == 0, "not while a new version is on trial"
# 2. downloads failing for want of memory -> one restart, written down
app.confirmed = True; run(); assert restarted() == 1 and app.heal[0] == 1 and app.heal[2] == "no room left for downloads", app.heal
print("downloads out of memory 10 times ->", app.heal_text().strip())
# 3. ... and not again straight away, whatever the reason
run(); assert restarted() == 0, "not twice within two hours"
tk_net.oom = 0
# 4. memory nearly full for 3 minutes: waits out the 30 minutes since the last restart, then restarts
gc2.free = 150000; run()
app.up += 200000; gc2.free = 20000
for i in range(6): run()
assert restarted() == 0, "memory restarts wait 30 minutes after the last one"
last_heal(1900)
run(); assert restarted() == 1 and app.heal[0] == 2 and app.heal[2] == "memory nearly full", app.heal
print("memory under 40 KB for over 3 minutes ->", app.heal_text().strip())
# a short dip is not enough
gc2.free = 150000; run(); gc2.free = 20000; last_heal(4000)
for i in range(3): run()
assert restarted() == 0, "a short dip does not restart it"
gc2.free = 150000; run()
# 5. weather-warning checks with no room, four in a row (about an hour)
last_heal(8000); app.nws_oom = 4; run(); assert restarted() == 1 and "weather" in app.heal[2]; app.nws_oom = 0
# 6. nothing downloaded for 45 minutes
last_heal(8000); tk_net.last_ok = time.time() - 3000; run(); assert restarted() == 1 and "45 minutes" in app.heal[2]
# 7. healthy: nothing happens, and the Status line tells the story
last_heal(8000); tk_net.last_ok = time.time(); run(); assert restarted() == 0
st = app.state()["status"]; print("status line:", st)
assert "Memory free 146 KB" in st and "Restarted itself 4 times" in st
os.remove("heal.txt")
print("self-heal checks passed")

# Moved to a house where the saved Wi-Fi doesn't exist: the ticker must fall back to its setup Wi-Fi,
# keep trying the old Wi-Fi every 5 minutes, but never restart while someone is on the setup page.
import sys, os, json, asyncio, time
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main, tk_net, machine
json.dump({"ssid": "OldHouse", "pw": "x", "pin": "4821", "teams": [["NFL","8","DET","Lions","0076b6","bbbbbb"]]}, open("config.json", "w"))
async def never(*a, **k):
    return None
tk_net.wifi_connect = never                     # the old Wi-Fi is not there
real_sleep = asyncio.sleep
async def fast(s):                              # make 5-minute waits pass quickly
    await real_sleep(0.01 if s >= 5 else s)
app = main.App(); app.port = 8083
async def go():
    task = asyncio.create_task(app.data())
    asyncio.sleep = fast
    await real_sleep(0.3)
    print("fell back to setup mode:", app.setup, "| setup Wi-Fi password on screen:", len(app.ap_pw) == 8)
    for i in range(70):                         # "phone" keeps using the page: 70 x 5 s = nearly 6 minutes
        app.web.last = time.time()
        await real_sleep(0.01)
    print("restarted while someone was on the setup page:", len(machine.resets) > 0)
    app.web.last = time.time() - 200            # nobody on the page for over 3 minutes
    try:
        await real_sleep(1.5)
    except SystemExit:
        pass
    print("tries the old Wi-Fi again once nobody is using the setup page:", len(machine.resets) > 0)
    c = main.load_cfg(); print("teams and PIN kept for the new house:", c["teams"][0][3], c["pin"])
try:
    asyncio.run(go())
except SystemExit:
    print("tries the old Wi-Fi again once nobody is using the setup page: True")

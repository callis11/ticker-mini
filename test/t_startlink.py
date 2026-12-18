# After a power cut: the address and QR code show at start-up (30 s, or 2 minutes if the address changed),
# and go away once the phone page is opened.
import sys, os, json, time, asyncio
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main
json.dump({"ssid": "Home", "pw": "x", "welcomed": True, "last_ip": "192.168.1.50"}, open("config.json", "w"))
app = main.App(); app.ip = "192.168.1.50"
app.show_link_at_start("192.168.1.50"); left = time.ticks_diff(app.link_until, time.ticks_ms())
print("same address as last time: shows for", round(left / 1000), "s"); assert 29000 < left <= 30000
app.show_link_at_start("192.168.1.77"); left = time.ticks_diff(app.link_until, time.ticks_ms())
print("new address: shows for", round(left / 1000), "s | saved", app.cfg["last_ip"]); assert left > 110000 and app.cfg["last_ip"] == "192.168.1.77"
async def phone():
    await asyncio.start_server(app.web.handle, "0.0.0.0", 8084)
    r, w = await asyncio.open_connection("127.0.0.1", 8084)
    w.write(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n"); await w.drain(); await r.read(100); w.close()
asyncio.run(phone())
print("phone page opened: still showing the address?", time.ticks_diff(app.link_until, time.ticks_ms()) > 0)
assert time.ticks_diff(app.link_until, time.ticks_ms()) <= 0
print("start-up address checks passed")

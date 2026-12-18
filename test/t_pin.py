# The phone page's PIN: requests without the right PIN are refused; the page itself still loads;
# ten wrong tries lock it for five minutes; the state never carries the PIN or the Wi-Fi password.
import sys, os, json, asyncio, time
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main
app = main.App(); app.cfg["pin"] = "4821"; app.cfg["pw"] = "secret-pw"; app.ip = "127.0.0.1"
async def req(text):
    r, w = await asyncio.open_connection("127.0.0.1", 8082)
    w.write(text.encode()); await w.drain()
    d = b""
    while True:
        part = await r.read(4096)
        if not part:
            break
        d += part
    w.close()
    return d.decode().split("\r\n")[0], d.decode().split("\r\n\r\n", 1)[-1]
async def go():
    await asyncio.start_server(app.web.handle, "0.0.0.0", 8082)
    st, body = await req("GET / HTTP/1.1\r\nHost: x\r\n\r\n"); print("page without PIN ->", st); assert "200" in st and "pinbox" in body
    st, _ = await req("GET /s HTTP/1.1\r\nHost: x\r\n\r\n"); print("settings without PIN ->", st); assert "403" in st
    st, _ = await req("GET /s HTTP/1.1\r\nHost: x\r\nX-Pin: 1111\r\n\r\n"); print("settings, wrong PIN ->", st); assert "403" in st
    st, body = await req("GET /s HTTP/1.1\r\nHost: x\r\nX-Pin: 4821\r\n\r\n"); print("settings, right PIN ->", st); assert "200" in st
    assert "4821" not in body and "secret-pw" not in body and "ap_key" not in body, "state must not carry secrets"
    b = json.dumps({"a": "forget"})
    st, _ = await req("POST /do HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n%s" % (len(b), b)); print("Change Wi-Fi without PIN ->", st); assert "403" in st and app.cfg["ssid"] == main.load_cfg()["ssid"]
    t0 = time.time()
    for i in range(10):
        await req("GET /s HTTP/1.1\r\nHost: x\r\nX-Pin: 0000\r\n\r\n")
    st, body = await req("GET /s HTTP/1.1\r\nHost: x\r\nX-Pin: 4821\r\n\r\n"); print("after 10 wrong tries, even the right PIN ->", st, body, "(%.0f s spent guessing)" % (time.time() - t0)); assert body == "LOCKED"
    app.web.locked = 0
    st, _ = await req("GET /s HTTP/1.1\r\nHost: x\r\nX-Pin: 4821\r\n\r\n"); print("after the lock ends ->", st); assert "200" in st
    print("PIN checks passed")
asyncio.run(go())

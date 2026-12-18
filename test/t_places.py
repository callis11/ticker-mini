# Merged from the phone-tabs work: up to 3 weather towns, the welcome hold, Move to a new Wi-Fi, Erase everything.
import sys, os, json, asyncio
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main, tk_data
json.dump({"ssid": "Home", "pw": "x", "place": "49282", "town": "Somerset Center", "lat": 42.0, "lon": -84.4,
           "order": "GRB", "pin": "4821", "teams": [["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"]]}, open("config.json", "w"))
app = main.App()
print("old one-town settings carried over:", app.cfg["places"]); assert app.cfg["places"][0][:2] == ["49282", "Somerset Center"]
app.apply({"places": ["49282", "Jackson, MI", "jackson, mi", "48226", "49684"]})
print("towns kept (3 most, no repeats):", [p[0] for p in app.cfg["places"]]); assert [p[0] for p in app.cfg["places"]] == ["49282", "Jackson, MI", "48226"]
assert app.cfg["places"][0][2] == 42.0, "a town already looked up keeps its spot on the map"
st = app.state(); print("phone page sees:", st["places"], "| welcomed:", st["welcomed"]); assert st["places"][1] == ["Jackson, MI", ""]
WX = {"temp": 30, "feels": 25, "code": 3, "days": [("TUE", 3, 31, 22), ("WED", 0, 35, 25)], "off": -18000}
app.wxs = {"49282": WX, "Jackson, MI": dict(WX, temp=33)}; app.cfg["places"][1][1] = "Jackson"
p = [(k, d) for k, d, ms in app.build_plan() if k == "weather"]; print("weather turns in Mix:", p); assert p == [("weather", 0), ("weather", 1), ("weather", 2)]
app.apply({"places": ["Jackson, MI"]}); print("first town now:", app.cfg["place"], app.cfg["town"], "| weather kept:", app.wx is not None)
assert app.cfg["town"] == "Jackson" and app.wx["temp"] == 33 and "49282" not in app.wxs
app.apply({"place": "48104"}); print("setup page's single town replaces only the first:", [p[0] for p in app.cfg["places"]]); assert [p[0] for p in app.cfg["places"]] == ["48104"]
app.apply({"welcomed": True}); assert app.cfg["welcomed"] is True
async def acts():
    app.action("forget"); await asyncio.sleep(0)
asyncio.run(acts())
c = main.load_cfg(); print("Move to a new Wi-Fi: Wi-Fi forgotten:", c["ssid"] == "", "| teams kept:", c["teams"][0][3], "| welcome shows again:", c["welcomed"] is False)
assert c["ssid"] == "" and c["teams"][0][3] == "Lions" and c["welcomed"] is False and c["pin"] == "4821"
app.cfg["ap_key"] = "12345678"; app.action("reset")
c = main.load_cfg(); print("Erase everything: teams back to", [t[3] for t in c["teams"]], "| PIN", repr(c["pin"]), "| colour order kept", c["order"], "| setup key kept", c["ap_key"])
assert c["pin"] == "" and c["order"] == "GRB" and c["ap_key"] == "12345678" and c["places"] == [] and c["teams"][0][3] == "Michigan St"
d1 = main.load_default(); d1["teams"].append(1); assert len(main.load_default()["teams"]) == 5, "DEFAULT must not be shared"
print("towns, welcome and erase checks passed")
app = main.App()
print("setup Wi-Fi open (no code) by default:", app.cfg["setup_lock"] is False); assert app.cfg["setup_lock"] is False
app.apply({"setup_lock": True}); assert app.state()["setup_lock"] is True
print("setup Wi-Fi code can be switched off: checks passed")

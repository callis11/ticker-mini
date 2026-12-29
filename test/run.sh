#!/bin/sh
# Tests the Mini program on a desk computer, with no board.  Needs a MicroPython "unix" build:
#   git clone --depth 1 https://github.com/micropython/micropython && cd micropython
#   make -C mpy-cross && make -C ports/unix submodules && make -C ports/unix
# then:  MP=/path/to/micropython/ports/unix/build-standard/micropython sh run.sh
# Pictures of every screen land in out/ (sheet_*.png).  Python 3 with Pillow is needed for those.
set -e
RIG=$(cd "$(dirname "$0")" && pwd); MINI=$(dirname "$RIG")/board; export RIG MINI   # MINI = the files that go on the board
: "${MP:?set MP to the micropython unix program}"
mkdir -p "$RIG/fixtures" "$RIG/out/screens" "$RIG/out/run" "$RIG/out/work/logos"
rm -f "$RIG"/out/screens/*.raw "$RIG"/out/run/*.raw
# one real ESPN score page, recorded by someone else's public project (not kept in this repository)
[ -f "$RIG/fixtures/nfl_sample.json" ] || curl -sf -o "$RIG/fixtures/nfl_sample.json" \
  https://raw.githubusercontent.com/WallyMagill/gameday/ff7560fb298279874d3d301ac5f381afc5a0104f/fixtures/replay/nfl-20260911-0210/060.json
cd "$RIG/out/work"; rm -rf teams config.json logos; mkdir -p logos; cp "$MINI"/page.html "$MINI"/setup.html "$MINI"/trivia.txt "$MINI"/history.txt "$MINI"/*.fnt .
python3 "$RIG/make_logos.py"
echo "== 1. page reader on a real ESPN page"; "$MP" "$RIG/t_walk.py"
echo "== 1b. logos: faded edges blended onto black"; "$MP" "$RIG/t_logo.py"
echo "== 1c. power limiter";                 "$MP" "$RIG/t_power.py"
echo "== 1d. channel names";                  "$MP" "$RIG/t_tv.py"
echo "== 1e. game states in whole words";      "$MP" "$RIG/t_tight.py"
echo "== 2. every screen";                    "$MP" "$RIG/t_screens.py"
echo "== 2f. v1.13 features";                 rm -f config.json; "$MP" "$RIG/t_features.py"
echo "== 2g. updates over Wi-Fi (signed)";    python3 "$RIG/make_release.py"; echo ok > "$RIG/out/rel/which"
python3 "$RIG/fake_server.py" > "$RIG/out/server_upd.log" 2>&1 & USRV=$!; sleep 2
rm -rf "$RIG/out/updwork"; mkdir -p "$RIG/out/updwork"; cp "$MINI"/* "$RIG/out/updwork/"
(cd "$RIG/out/updwork" && "$MP" "$RIG/t_update.py"); kill $USRV 2>/dev/null || true; sleep 1
echo "== 2i. 2.16: from the Pi version, and room on the storage"; rm -f config.json upd_check; "$MP" "$RIG/t_216.py"; rm -rf logos; mkdir -p logos
echo "== 2h. looks after itself (self-restart)"; rm -f config.json heal.txt; "$MP" "$RIG/t_heal.py"
echo "== 2b. top and bottom choices";       rm -f config.json; "$MP" "$RIG/t_plan.py"
echo "== 3. panel test file";                 rm -f config.json; "$MP" "$RIG/t_panel.py" || true
echo "== 2d. weather towns, welcome, erase";  rm -f config.json; "$MP" "$RIG/t_places.py"
echo "== 2e. address after a power cut";   rm -f config.json; "$MP" "$RIG/t_startlink.py"
echo "== 2c. TV delay";                         rm -f config.json; "$MP" "$RIG/t_delay.py"
echo "== 4. first-time Wi-Fi setup";          rm -f config.json; "$MP" "$RIG/t_setup.py"
echo "== 4b. phone-page PIN";                  rm -f config.json; "$MP" "$RIG/t_pin.py"
echo "== 4c. moved to a house without its Wi-Fi"; rm -f config.json; "$MP" "$RIG/t_move.py" | head -3
echo "== 5. the whole program for ${SECS:=140} seconds against a stand-in ESPN (small memory: ${HEAP:=400k})"
rm -rf logos teams; mkdir -p logos
echo '{"ssid": "HomeWiFi", "pw": "secret-pw", "place": "49282", "mode": "mix", "teams": [["NFL","8","DET","Lions","0076b6","bbbbbb"],["CBB","127","MSU","Michigan St","18453b","ffffff"]]}' > config.json
python3 "$RIG/fake_server.py" > "$RIG/out/server.log" 2>&1 & SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT; sleep 2
"$MP" -X heapsize=$HEAP "$RIG/t_run.py" $SECS 2>&1 | grep -v "clock not set"
echo "== 6. the demo site draws the same dots as the real program"
python3 "$(dirname "$RIG")/demo/build.py" --check
if command -v node >/dev/null && node -e "require('playwright')" 2>/dev/null; then node "$RIG/t_demo.js"; else echo "skipped (needs node with playwright)"; fi
python3 "$RIG/sheet.py" "$RIG/out/screens" "$RIG/out/sheet_screens_a.png" 1_ 2_ 3_ 4_ 5_ 6_ 7_ 8_ 9_ 10_
python3 "$RIG/sheet.py" "$RIG/out/screens" "$RIG/out/sheet_screens_b.png" 11_ 12_ 13_ 14_ 15_ 16_ 17_ 18_
python3 "$RIG/sheet.py" "$RIG/out/screens" "$RIG/out/sheet_screens_c.png" 19_ 20_ 21_ 22_ 23_ 24_
python3 "$RIG/sheet.py" "$RIG/out/screens" "$RIG/out/sheet_screens_e.png" 45_ 46_ 47_ 48_ 49_
python3 "$RIG/sheet.py" "$RIG/out/screens" "$RIG/out/sheet_screens_d.png" 25_ 26_ 27_ 28_ 29_ 30_ 31_ 32_ 33_ 34_ 35_ 36_ 37_ 38_ 39_ 40_

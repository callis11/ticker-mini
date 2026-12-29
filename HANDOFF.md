# Ticker Mini: handoff

Start here in a new chat about the Mini. `README.md` is the setup guide written for Andrew; this file is where
things stand and the technical side. Andrew wants direct recommendations, research first, everything tested
before it is called working, and this file updated after every change.

## PI VERSION (started Dec 20, 2026, overnight) -- `pi/` and `hardware/pi-mount/`
Andrew: the Interstate can't match the big bar ticker's image and its 520 KB limits games and features. New hardware per gift (due Dec 22): Raspberry Pi 3B+
(1 GB) + Adafruit RGB Matrix Bonnet #3211, same two 64x64 P2 panels, one 5 V 4 A barrel supply into the bonnet. Interstate tickers ship Dec 22; the Pi is swapped
in after Christmas. **`board/` and `release/` were not touched and must not be for Pi work.** Setup steps for Andrew: `pi/README.md`.

**State (Dec 21, 6:25 AM): installed and running on Andrew's first Pi 3B+ (`scoreboxpi`, 192.168.4.75, Trixie, card locked, home Wi-Fi rejoined by itself, phone page opens). `pi/check.py` there:
all 22 pins ok; live ESPN ok for scores, standings, Top 25, news, team page, schedule and NFL / NBA / NHL game details (NHL has no win chance: ESPN gives none). LED library built by the
`pip install` way (`make build-python` no longer exists). STILL OPEN: power reads low even at rest (cable or plug). NOT YET TRIED: bonnet, any panel, the setup hotspot, a live game.** That Pi still runs 3.0; the repository is at 3.3
(3.1, 3.2 and 3.3 below have only run on a computer). To update it: `sudo sbt unlock`, wait 2 minutes, run install.sh again. No signed release yet.

| File | Job |
| --- | --- |
| `pi/ticker_pi.py` | `App`: settings, download schedule (`jobs`), alerts, `build_plan` / `extras`, render loop (`step`), joining Wi-Fi / setup mode |
| `pi/tp_data.py` | every web page -> simple objects; plain functions, run in 2 helper processes so parsing never stalls the scroll |
| `pi/tp_draw.py` | letters (Barlow Condensed / Oswald, spaced dot by dot in `mask`), logos (crop, LANCZOS, colour x1.25), weather icons, `Panel` (rgbmatrix, brightness, tone, power limiter), QR |
| `pi/tp_screens.py` | one function per screen, each returns a 128x64 picture |
| `pi/tp_web.py`, `page.html`, `setup.html` | phone page: the board's API (`/s /set /do /teams /scan /wifi`) plus `/copy` and `/frame.png` (live preview) |
| `pi/tp_net.py` | nmcli: profile kept in DATA/nm, open hotspot at 192.168.4.1 |
| `pi/tp_update.py`, `boot.py`, `release.py` | signed updates, same RSA key, own manifest `pi/release/` with `"kind":"pi"`; whole versions in DATA/app/<v>/, back out after 3 failed starts |
| `pi/install.sh`, `data.sh`, `*.service`, `sbt` | installer, writable part, services, helper command (`sbt log/test/unlock/lock`) |
| `pi/test/run_tests.py` | everything; `screens.py` draws `out/contact_sheet.png`; `fake_espn.py` is the stand-in ESPN |

Decisions: root is read-only (raspi-config's overlay); DATA = `/var/lib/scoreboxticker` is a 128 MB ext4 file (journalled) on the boot partition, which overlayroot leaves
writable (read in its source: vfat is "fs-unsupported"). install.sh moves the Imager Wi-Fi into DATA so Erase / Move really forget it. Settings use the board's keys;
`amps` goes to 4 on the first Pi start (`hw` marks that). Time zone comes from the weather town (`zone`). No ParlayLabs or picks anywhere; line, O/U only.
Leagues added: EPL, MLS, UCL, PGA, NASCAR (off until chosen). `college_all` asks ESPN for groups=80 / 50. `bot` gained "live".
Panel defaults: adafruit-hat-pwm, slowdown 2, pwm_bits 9, lsb 130 ns (guess between the bar ticker's 8 and the library's 11; judge by eye).

**In:** everything the Interstate does, 4-at-once live grid, no game limit, unlimited teams (40), team cards (record, standing, streak, last, countdown) and next 3 games, live game pages
(last play, leaders, stats, scoring, win chance), standings, Top 25, news, animations (touchdown, field goal, goal, home run, buzzer-beater, win, upset).

Dec 21: `mapping` can be "regular" (jumper wires or a Triple Bonnet, `install.sh --wires`; wiring table in pi/README.md, from the LED library's standard pinout, untested here);
`--demo` and `demo-windows.bat` run it on a laptop with live ESPN (untested on Windows itself).

Dec 21, first real Pi 3B+ (`scoreboxpi`, 192.168.4.75, Trixie): pins all fine by `pi/check.py` after a jumper-wire test burnt a small P2 panel (cause unknown); under-voltage 0x50005 on
a 3 A plug, cable suspected. install.sh adjusted for Trixie (netplan / cloud-init Wi-Fi) and stops when power is low; ran fine Dec 21. Andrew now plans ONE P2.5 128x64 panel (320 x 160 mm,
AliExpress) per ticker: same dots, no software change; the seam bracket does not fit it, a new Pi holder is needed (wants a photo of the back). Bonnet due Dec 22.

**3.8 (Dec 22, afternoon): new-user walk-through of both versions, then a read of the code. Andrew: "I am not going to be able to really test
this out. I need you to run through them as a new user ... then go through the code".** Method: the real program from an empty card with a
stand-in ESPN and a stand-in for nmcli, driven like a friend's phone (Playwright, 390 px): setup page -> wrong password -> right password ->
PIN -> welcome -> teams, towns, message, every mode / layout / bottom-line / logo choice -> every Settings button -> plug pulled -> Move to a
new Wi-Fi -> Erase everything. Found and fixed:
- **Writing over the logos in live games** (the 3.6 complaint, still there for live states): every college basketball game ("4:31 2ND HALF"),
  "1ST INTERMISSION", "SHOOTOUT", "DELAYED", "4TH & INCHES", "BOT 10TH", "POSTPONED". `tp_screens.shorter / fit / fitted`: the words are said
  shorter a step at a time before they may run over anything ("2ND", "1ST INT", "SO", "DELAY", "4TH&IN", "BOT 10", "PPD"), then cut as the last
  resort. Used by `sports`, `_wide`, `_cell`. New permanent test `pi/test/overlap.py` (run by run_tests section 1): ~100,000 game screens
  (7 leagues x states x scores x lines x channels x every logo size x the 4-game grid), no lit dot may fall inside a logo's box or on the edge.
- **WI-FI SETUP screen: "SCAN, OR JOIN" ran under the code to scan** (the first screen a friend sees). Now sized to the room; test `code_clear`.
- **The bonnet works itself out: `mapping` "auto" (new default).** Before, "adafruit-hat-pwm" was the default and needs the GPIO4-GPIO18 wire:
  an unsoldered bonnet stayed DARK. `tp_draw.bonnet_wire()` (pinctrl: GPIO18 read with pull-down then pull-up while GPIO4 is driven high / low;
  both left as inputs so nothing fights the LED library) -> `pick_mapping`: wire found = adafruit-hat-pwm, not found or unsure = adafruit-hat
  (lights on every bonnet). Settings > Advanced shows which it found (`mapping_now`). Hand-picked values still work. **cfgv 3 moves old
  "adafruit-hat-pwm" and "regular" settings to "auto" once** (Pi 1 was installed with `--wires`; both gifts are on bonnets). Jumper wires again:
  Settings > Advanced > "No bonnet", or install.sh `--wires`. `pi/check.py` now runs with the bonnet on (4 and 18 let go of each other) and
  says whether the wire is soldered. NOT TESTED ON HARDWARE: no Pi with a bonnet was reachable from here; the logic is tested with a stand-in pinctrl.
- **Phone page told lies when a change did not get through:** `send()` swallowed the failure, so "Added Lions." showed and "+ Add a team" stayed
  hidden. `send()` now only resolves once the ticker saved it; a failure says so and redraws.
- A town the map service does not know said "Looking that up..." for ever: now "Not found. Remove it and try the ZIP code." (`places_bad`).
- Status said "7 of 6 teams' records loaded" after removing a team: counts only current teams.
- Upset card: the red line sat against the red frame; moved a dot left. Unused imports / a dead variable removed (pyflakes clean).
Released and checked from GitHub the way a ticker does it (Dec 22, ~4 PM): Pi 3.8 (`pi/release/`, 19 files) and board 2.15 (`release/`, 22 files),
both at commit 4697ca0, signatures good, every file's size and fingerprint right. Both test suites pass.
Andrew's Pi 1 read at that time (192.168.4.84, Wi-Fi SpartanHouse): **still 3.5** (never tapped the update since), `mapping` "regular", ZIP 48864 Okemos,
no PIN, 105 games, 894 logos, 124 F, no download problems. It needs "Check for an update now" (3.5 -> 3.8 moves it to the bonnet setting).
Pi 2 (`scoreboxpi2`) still unknown ("not loading up"). The Interstate at 192.168.4.65 did not answer (off, or a new address).
Walk notes that are NOT bugs: the to-do card is hidden from the start because a new ticker already has the five Michigan teams and the ZIP
typed at setup; after "Move to a new Wi-Fi" the friend picks a new PIN; the stand-in's team names read "The Lions".

**THE TWO PI TICKERS WERE GIVEN OUT Dec 22, about 9:15 PM. Nobody can re-flash them, SSH to them, or watch their panels. Read this before releasing.**
- Not known: whether either took 3.13 before it left, and whether 3.13 cures the flicker. Nightly update was ON on both when last read, so they take
  whatever is signed on main the first night they are on a friend's Wi-Fi. The only evidence we can get is a friend's screenshot of Settings > Status
  ("Panel redrawn N times a second (slowest M)").
- **Never change the boot files or the kernel from an update** (`cmdline.txt`, `config.txt`, kernel, modules). The program runs as root and the boot
  partition is writable, so it could; a bad write leaves a ticker that does not start, with nobody able to fix it. Andrew was told this will not be done.
- Only ship what is proven in the rig AND cannot make the picture worse. An unproven idea goes out switched off, or not at all.
- Read from the kernel source (raspberrypi/linux rpi-6.12.y, `irq-bcm2836.c` / `irq-bcm2835.c`), Dec 22: on the stock 64-bit kernel EVERY interrupt that
  comes through the GPU (USB, Wi-Fi, SD card) moves the routing to the next ACTIVE core (`armctrl_ack_irq` -> `bcm2836_arm_irqchip_spin_gpu_irq`, test is
  `cpu_active`). isolcpus, irqaffinity and `calm()` do not affect it and there is no runtime switch; the library's patched kernel is the only real cure.
- `install.sh` already turns off audio, Bluetooth, hciuart, ModemManager, triggerhappy, swap, the apt timers, and keeps the journal in RAM. Nothing left there.
- **One untested idea that stays inside the running program (now in 3.14 as a switch that is OFF unless someone turns it on, see below):** the 3B+'s USB hub + Ethernet chip (not used; the tickers are on Wi-Fi) keeps the USB
  controller interrupting, reported at 1,000 to 8,000 a second on these boards, a quarter of which land on the LED core. Unbinding it while the program
  runs (`echo 1-1 > /sys/bus/usb/drivers/usb/unbind`, back with `bind`, gone after a restart) should remove most of what reaches that core. NOT tried on
  a Pi 3B+ with Trixie, and not proven to be what the eye sees. Test first on any Pi 3B+ (no panel needed: compare the CPU3 column of
  `/proc/interrupts` before and after), keep wired Ethernet working if a cable is in, and add an automatic undo. Do not send it blind.

**3.20 (Dec 23, about 2:05 AM), by the chat with the key: the PIN on the Wi-Fi setup page is optional; news starts on Fox and ESPN; a ticker looks for an update right after joining a new Wi-Fi.** Andrew: "give the option to put a
pin in, not mandate a pin". `save_wifi` takes an empty PIN (and then CLEARS any PIN already on the card, so a card that came from another
house does not lock its new owner out); `setup.html` says "(you can skip this)", checks four digits only if something was typed, and the
"Saved" words no longer assume a PIN. Checked in a browser against the stand-in Wi-Fi: saved with no PIN, joined, the phone page opened with no
PIN box.
- **Released:** code `d40b70f`, signed manifest `470a523`; GitHub served 3.20 with a matching signature at 2:00:57 AM. Gate passed from
  3.12, 3.13, 3.14, 3.15, 3.16, 3.17, 3.18 and 3.19 (installed by each old updater, 66 screens from the installed copy, run through boot.py).
  NOT yet seen on a real ticker. Andrew was told: on the 64 GB card (in the ticker, still flickering on its old version) tap Check for an
  update now, wait for "Version 3.20" and about 3 minutes for the flicker to stop, then Move to a new Wi-Fi and unplug.
- **Also in 3.20, asked while it was being made:**
  - "news default Fox and ESPN": `DEFAULT["outlets"] = ["fox", "espn"]`, `cfgv` 8. A ticker that was on Fox alone (the 3.17 to 3.19 starting
    value) gets ESPN once; any other choice, and ESPN turned off afterwards, stays. ESPN only has sports, so top/business/tech stay Fox.
  - "after new wifi, update as well": `save_wifi` sets `wifi_new` in the settings; the first time `look_after` sees the ticker online on that
    Wi-Fi (something downloaded, clock right, version not on trial) it clears the mark, THEN looks for an update at once (`update(True, 3)`:
    up to three tries a minute apart when GitHub cannot be reached; "up to date" and "REFUSED" are answers, not failures). Off when
    automatic updates are off. Mark cleared first so a version that will not start can never make it loop. `upd_lock`: one look at a time.
    The setup page's "Saved" words say a newer version is installed first. Seen in the running program against the stand-in Wi-Fi:
    "joined a Wi-Fi from the setup page: looking for an update".
  - A card with a PIN keeps it through the update (checked from 3.12, 3.14, 3.15, 3.17: PIN still asked for, still on the card).
- About 1:54 AM Andrew: on the 8 GB card he tapped update and then reset, so it has forgotten its Wi-Fi and is on 3.18 or 3.19 (not known
  which). Both have the flicker cure and it updates itself the first night; only the setup page there still insists on a PIN.
- **Read from the real ticker at 1:32 AM (8 GB card, by then on 3.18):** Fox News as the outlet with "No download problems": the real Fox
  feed parses. Sockets off straight after the update's restart (carried over, as designed). "Panel redrawn 93 times a second (slowest 89)".
- 1:40 AM: he put the ticker's own 64 GB card back in ("blinking or flickering": it is still on an old version, told to update from the phone).
  Whether the 8 GB card got 3.19 and "Move to a new Wi-Fi" before it came out is NOT known; he offered to put it in the PC's reader so the
  settings file can be read off its `bootfs` drive (`scoreboxticker.img`, an ext4 image: `debugfs -R "cat /config.json"`). Do not show its
  Wi-Fi password if it is still there; only say whether it is.

**3.19 (Dec 23, about 1:25 AM), by the chat with the key: three things Andrew decided with the ticker in front of him.**
- **A team with nothing left to play is left off** ("football for msu is done.. we dont need to see it until august unless they are in a
  bowl"): `App.in_season(t)` = playing now, or a game within 35 days, or one in the last 4 days. Its card, its NEXT UP list and its row in MY
  TEAMS are skipped otherwise. 35 days and not "any game" because next season's opener is on the schedule months ahead. A bowl, a play-off game
  or the opener in August brings it back by itself.
- **"With a bottom line" now really means it** ("Bottom line vs full doesnt work"): before, big logos (48) quietly kept every game full screen
  in both layouts, so the switch only changed weather, trivia and clock screens. Now in layout `line` every game screen has the bottom line and
  is drawn with medium logos (`sports(..., 40)`), whatever `logo` says. The two settings keep each other honest: choosing Big logos sets Screen
  to Full screen; choosing "With a bottom line" turns Big into Medium. `cfgv` 7 turns `logo` 48 into 40 on tickers that have layout `line`, so
  the phone page says what the panel shows.
- **Medium logos are the default** ("defailt mediam"): `DEFAULT["logo"]` 40. A new ticker starts with the bottom line under medium logos.
- Found while reading his ticker at 1:14 AM: it was still on 3.15 with nothing changed, although he had been "updating" and tapping
  settings. His phone was almost certainly on the OLD card's address. The 8 GB card is at 192.168.4.103 (`scoreboxpi3.local`).
- Not done, asked once: Slow as the usual speed of the bottom line (he was told to try it from the phone and say).

**3.18 (Dec 23, about 1:10 AM), by the chat with the key: two screens Andrew photographed on the real panel.**
- **A team's NEXT UP list** (`team_sched`): who ("VS PENN") and when ("TUE 8:00 PM") were each drawn with no thought for the other, so a
  game THIS WEEK (a day and a time, the widest kind of "when") ran into the team: his photo reads "VS PENNUE 8:00 PM". Same on the Lions'
  list. Now `sched_fit()` picks one letter size for the whole list in which every row has room, saying the time more briefly on a row that
  needs it (`brief()`: "TUE 8PM", then "8:30P"); only in the smallest letters is a team ever cut. The rig never showed it because its
  stand-in games are all weeks away ("JAN 2").
- **Team card with no game coming** (MSU football, season over): "NO GAME SCHEDULED YET" was 139 dots wide on a 128-dot panel and lost both
  ends. Now "NO GAME SCHEDULED", through `fitted()`.
- In his first photo the record row ("4-8") looks half missing: that is the phone camera catching the panel between redraws (the same dark
  band crosses the logo), not the ticker. He was told.
- New checks in `run_tests.py`: 198 who/when pairs never run together and no name is cut while smaller letters would do; a drawn list with
  three games this week keeps a gap between who and when on every row; the card's last line stays inside the panel.

**3.17 (Dec 23, about 1:00 AM), by the chat with the key: whose news, and who won.** Both asked for by Andrew with the cured ticker in front of him.
- **News outlets** ("only have fox news but options for more"): `tp_data.OUTLETS` = Fox News (its own feeds on `moxie.foxnews.com/google-publisher/`:
  `latest.xml`, `sports.xml`, `tech.xml`, and `moxie.foxbusiness.com/.../latest.xml`), ESPN (sports only), NPR, BBC, Google News. Setting
  `outlets`, **default `["fox"]`, which every existing ticker takes too** (they had no such setting). `fetch_headlines(topic, leagues, outlets)`:
  the chosen outlets and only those, a turn each, the same headline shown once; a chosen outlet that is down is NOT replaced by another; if no
  chosen outlet has that kind of news (ESPN and "Top stories") the old chain stands in. Changing outlets clears the old headlines and fetches at
  once. Phone page: under "Which news", a row "From" of chips, never none. **The real Fox feed has not been read by this code yet** (the rig
  uses a stand-in): check a real ticker's Status for "download hl:top:fox" problems after it updates.
- **Who won** (he chose "C" from a sheet of three): with Big logos the two scores are one above the other; each now has a small arrow in its
  team's colour pointing at its team and sits a little toward it (`arrow()`), live or final. Once a game is over the LOSER'S LOGO IS DIMMED
  (`fade()`, 32%), Big and Medium logos alike. Nothing else on those screens moved; the overlap run still passes.
- Real steady numbers from the cured ticker, 23 minutes up, for whoever tunes the rate next: "Panel redrawn 93 times a second (slowest 89)" with
  `refresh` 100 and `pwm_lsb` 260. So the 100-a-second cap is NOT reached: a redraw takes about 10.7 ms, not the 6 ms 3.13 assumed. The timer
  count (about 6,170 a second = 2 per row pair per redraw) says the LED library SLEEPS for the two longest pulses at 260 ns, which it did not at
  130 ns (202 redraws a second then). It looks right to Andrew as it is; do not touch it blind.
- Release gate for 3.17: installed with the 3.12, 3.13, 3.14, 3.15 and 3.16 updaters; 66 screens from each installed copy; each run by `boot.py`.
- 12:49 AM, Andrew: "slow on the scroll as a base line". Read as: make Slow the usual speed of the bottom line. Not done; he was asked to confirm.
- Still open from his list: the MSU football card (and, he says, the MSU schedule screen) "gets cut off": no photo yet, not reproduced; a font
  review for one P2.5 panel.
- **Cards tonight:** he still wants the 8 GB card to go to the other friend (and that friend's 64 GB card back for another gift), and the 64 GB
  card that belongs to the ticker on his bench put back and checked. The 8 GB card was installed with `--no-lock`: it needs `sudo sbt lock`
  (and, if he says yes, `sudo systemctl disable ssh` first) and then Settings > Move to a new Wi-Fi before it leaves.

**3.16 (Dec 23, about 12:45 AM), by the chat with the key: THE FLICKER IS CURED ON A REAL Pi 3B+, AND THE CURE IS NOW ON BY ITSELF.**
Andrew built the spare 8 GB card in his one remaining ticker (fresh Trixie Lite 64-bit, installer, came up on 3.15) and this chat read its page.
- **First numbers ever from a real Pi 3B+** (`scoreboxpi3`, 192.168.4.103, kernel `6.18.65+rpt-rpi-v8`, bonnet found as `adafruit-hat-pwm`):
  the LED core was interrupted 8,091 times a second: **timer 5,843, USB 2,036, mmc1 166** (logos downloading). The timer ones are the LED
  library's own sleeps (about 2 per row pair per redraw), not disturbance. USB at 2,036 is a quarter of the chip's 8,000 a second: the
  rotation over all four cores, exactly as read from the kernel source.
- Andrew switched on 3.14's switch from the phone. Three minutes later Status read: "interrupted 6195 times a second (timer 6168, mmc1 22,
  Function 5) ... USB and network-cable sockets are off (8232 a second before)". **USB gone completely.** Andrew: "that did it", "this is the
  best its ever looked", "logo look great no flicker". So unbinding hub `1-1` is the whole cure; nothing hung, downloads carried on.
- **3.16 makes it the default:** `quiet` True (`cfgv` 6 turns it on once for every existing ticker; after that it is theirs to turn off). Same
  care as before (a Pi 3 only, on Wi-Fi, no cable with a link, the two-minute note on the card that turns it off for good if the ticker stops
  just after). New: a version that has run before (`App.proven`, from the updater's `current` file) switches them off 25 s after the program
  starts instead of 150 s, so a ticker that is plugged in is steady in about half a minute; a NEW version still waits for its two-minute
  confirmation. When the Wi-Fi goes the sockets come back (for a cable) and go off again by themselves two minutes after it returns (3.14 left
  them on until the next start, which would have brought the flicker back after any router restart). Not a Pi 3: nothing done, nothing said.
  Advanced now reads "Keep the Pi's USB and network-cable sockets off".
- **NO KERNEL CHANGE IS NEEDED and none was made.** The guide's ready-made kernel was never installed (it is 6.18.24, older than the 6.18.65
  a fresh card runs, and `CONFIG_OVERLAY_FS=m` means the read-only lock would have stopped working under it). A drop-in build was prepared here
  and then dropped: raspberrypi/linux tag `stable_20261127` IS 6.18.65, the guide's function patched into `irq-bcm2836.c`, gcc-14 cross, about 25
  minutes for `Image.gz` on 2 cores. If it is ever wanted: same release string (`6.18.65+rpt-rpi-v8`), the card's own `/boot/config-*`, compare
  CRCs against `modprobe --dump-modversions` of `brcmfmac` before trusting it. It would also move mmc1 (Wi-Fi/card) off the LED core.
- **Plan now:** no card swap for the friend (his ticker takes 3.16 by itself between 3 and 5 AM and is steady about 3 minutes after that
  restart); the ticker's own 64 GB card goes back in and updates from the phone; the 8 GB card (`scoreboxpi3`, NOT locked, ZIP 48864, default
  teams) is a finished spare for the next gift: `sudo sbt lock` it before it leaves.
- Still to read on a settled ticker: "Panel redrawn 92 times a second (slowest 57)" was measured 20 s after start with 450 logos coming in,
  so it says nothing yet about whether 100 a second is held. "a picture takes 32 ms to draw" was with the phone page open (it streams the picture).
- **Andrew's password for the Pi login was typed into the chat (4 digits). Not recorded here.** SSH with a password is on, on every gift.
  He was told a line to switch remote login off would come before cards leave; it has not been given yet.
- Release gate for 3.16: installed with the 3.12, 3.13, 3.14 and 3.15 updaters; 66 screens from each installed copy; each run by `boot.py`
  as 3.16 with the switch ON after the update (it was off or absent before) and the sockets untouched on a desk.
- News, 12:33 AM, Andrew: "only have fox news but options for more": Fox News as the one outlet to start with, others selectable.
- **Asked for at 12:25 AM, not started:** a choice of news outlet (Top stories is Google News, then NPR, BBC; Sports is ESPN); the MSU football
  card (season over, no bowl) gets cut off somewhere, photo asked for; on a final the winning SCORE is highlighted but not the team, which he
  finds unclear; a review of the fonts for one P2.5 panel.

**3.15 (Dec 22, about 11:45 PM), by the chat with the key: two small things found on the way to the kernel fix.**
- `set_aside()`: the core kept for the LEDs is recognised however the kernel's start-up line spells it (`isolcpus=3`, `isolcpus=domain,managed_irq,3`,
  `...,2,3`, `2-3`). Before, anything but the exact text `isolcpus=3` made Status say the fourth core was NOT set aside.
- Status (real LEDs only) ends its panel part with "The Pi's kernel is <uname -r>." so the kernel swap can be checked from a phone screenshot.
- ALL PI CHECKS PASSED; gate: installed with the 3.12, 3.13 and 3.14 updaters, 66 screens from each installed copy, each run by `boot.py`.

**Dec 22, 11:30 PM: THE PLAN ANDREW IS WORKING TO (it replaces "nobody can re-flash" above for the cards he can reach).** He has ONE Pi ticker at home
tonight, to test on and give away tomorrow. The other is at a friend's with a 64 GB card. He has a spare 8 GB card and his reader.
- The one ticker builds and proves both cards: **8 GB card first** (flash Lite 64-bit, hostname `scoreboxpi3`, installer with `--no-lock`, kernel
  step, look at the panel, `sudo sbt lock`, check, Settings > Move to a new Wi-Fi, card out) and it goes to the friend to swap in; **then the
  ticker's own card** gets the same kernel step. The friend sets up Wi-Fi and teams again from the phone (new card, empty settings) and keeps the
  64 GB card a few days as the way back; Andrew then reuses it for another gift. 8 GB is enough for good (system about 2.8 GB, ours under 1 GB,
  old versions are cleared by `tp_update`, the log is in RAM).
- Before any card work he was asked to do the ten-minute software test on that ticker: update, look, the 3.14 USB switch on, look, Status screenshot.
  **If that cures it no card needs changing** and the switch should become the default by update.
- 11:32 PM, Andrew: "it was flickering before i left so lets move past it". He is skipping the software test and going to the cards and the kernel.
- Kernel files: he was told twice that the guide's ready-made ones are on mega.nz, not ours and not checkable, and that this chat can build the
  same from raspberrypi/linux instead (checked: `gcc-aarch64-linux-gnu` installs here, 2 cores, about 3 hours). Suggested: guide's files tonight
  to learn whether the kernel cures it; ours before anything leaves the house if he says so. **No answer yet.**
- **The lock under a kernel that is not a package** (read from raspi-config, Trixie): `enable_overlayfs` only installs `overlayroot` and puts
  `overlayroot=tmpfs` on the start-up line. The overlay itself is set up by the initramfs (`initramfs8`, built for the PACKAGED kernel). A different
  kernel finds no `overlay` module of its own in there, so the card may quietly stay writable. Check after locking: `findmnt -no FSTYPE /` must say
  `overlay`. If it says `ext4`, the likely cure (NOT tried) is `sudo update-initramfs -c -k $(uname -r)` and copying `/boot/initrd.img-$(uname -r)`
  over `/boot/firmware/initramfs8` (keep the old one as `initramfs8.stock`), then locking again.

**Dec 22, 11:20 PM: Andrew has his card reader and asked for the patched-kernel steps.** He has not said whether a ticker is back in his hands; the
steps only work on one that is (at his house, on his Wi-Fi, SSH as `pi`). What he was given, and why each part is the way it is:
- Order: (1) update to 3.14 and look; (2) Status lines; (3) the USB switch, watched, which is the real test of it; only then (4) copy the whole card
  to a file with the reader (Win32 Disk Imager, Read), (5) the library guide's Option 2 kernel (6.18.24, two tarballs he downloads himself from the
  guide's mega.nz links: we cannot fetch or vouch for them), (6) check, (7) lock again. Anything wrong: write the copy back.
- **`cmdline.txt` is left alone.** The guide's patch keeps GPU interrupts on cores 0 and 1 (read it: `gpu_irq_cpus[] = { 0, 1 }`), so our `isolcpus=3`
  is enough. Its longer line isolates cores 2 AND 3 (our program expects three free cores) and adds `idle=poll` (every core spinning: heat, in a wood box).
- Extraction is not the guide's bare `tar -xzf ... -C /`: boot part with `--no-same-owner --exclude=cmdline.txt --exclude=config.txt` (a cmdline from
  someone else's card names the wrong root and the Pi does not start); root part with `--keep-directory-symlink --no-overwrite-dir --no-same-owner`
  (on Trixie `/lib` is a link to `/usr/lib`, and plain tar replaces such a link with a folder if the archive lists `lib/`, which kills the system).
  `kernel8.img` is copied to `kernel8.stock` first.
- **Not known, to watch for:** whether `sudo sbt lock` (overlayroot, built into the initramfs for the packaged kernel) still gives a read-only card
  under a kernel that is not a package: check `findmnt -no FSTYPE /` says `overlay` after locking. Whether the Option 2 build includes the Pi 3 patch:
  3.14's Status line ("The panel's core is interrupted ...") shows it, USB and mmc should vanish from it.
- **Small bug to fix at the next release:** `core_free()` looks for the exact text `isolcpus=3`, so any longer form of that setting (the guide's, or the
  one-line `sed` Andrew was given on Dec 22) makes Status say the fourth core is NOT set aside when it is.

**3.14 (Dec 22, about 10:10 PM), by the chat with the key: what interrupts the LED core is counted, and a switch (OFF unless turned on) for a Pi 3's
USB side.** Andrew, 9:47 PM: no spare Pi 3B+ to test on, and no Pi 4. So the idea above could only be tried on the gifts themselves, and it went out in a
form that changes nothing on a panel by itself. **None of this has run on a real Pi 3B+.**
- **Status has a new line:** "The panel's core is interrupted N times a second (USB n, mmc1 n, timer n)." The last column of `/proc/interrupts`, over
  30 seconds, busiest three (`tp_draw.irqs`, `irq_rate`). The names are whatever that Pi calls them ("dwc..." is shown as USB, `arch_timer` as timer);
  which `mmc` is the Wi-Fi and which the card is not known yet. Counted off to the side of the drawing (`App.hush`, in the data loop), real LEDs only.
  **This is the evidence to ask a friend for: one screenshot of Settings > Status** gives the redraw line (3.13) and this one.
- **Advanced > Picture has a new switch: "Turn off the Pi's USB and network-cable sockets"** (`quiet`, False, not in KEEP so Erase clears it). On:
  `hush` waits until this start is 150 s old AND its version is confirmed AND there is a before-number; does nothing unless it is a Raspberry Pi 3,
  no cable has a link, and the ticker is on Wi-Fi (the reason shows in Status); writes `DATA/usb-off.trying`, then `echo 1-1 > /sys/bus/usb/drivers/usb/unbind`
  and checks that the hub's entry went. Two minutes later the note is removed. Status then says "sockets are off (N a second before)" next to the new count.
- **How it undoes itself:** a restart of the Pi puts the sockets back (the program switches them off again 150 s in). Wi-Fi gone for 90 s: bound again,
  left on until the next start or until someone taps the switch again. The note still there at a start (the ticker hung, or lost power, inside the two
  minutes): `quiet` is saved False and Status says the switch turned itself off. An ordinary stop removes the note. Any exception in `hush` stops
  `hush` for that run and nothing else. A program restart with the sockets already off just carries on.
- Checked: new section in `run_tests.py` (a made-up `/proc`, `/sys` and kernel) and the phone page tapped in a browser (saves, says so, no page
  errors). ALL PI CHECKS PASSED; the new-user walk passes.
- Release gate, both ways a gift can arrive at it: installed with the 3.13 updater AND with the 3.12 updater (3 files downloaded, 18 copied), 66
  screens drawn from each installed copy with no missing letter files, each run by `boot.py` as 3.14 with the switch off and the sockets untouched;
  a 3.12 card (redraws 0, pulse 130) comes out at redraws 100, pulse 260. The gate is now a script idea worth keeping: previous commit, its
  version, the new version, a scratch card, a port, the old settings.
- **What to do with a friend's Status line:** USB in the hundreds or thousands -> ask them to turn the switch on and send Status again a few minutes
  later. USB small or missing -> the switch will not help; the next lever is the rate and slack (`refresh`, `pwm_lsb`), which need their redraw line.

**3.13 (Dec 22, about 8:50 PM), by the chat with the key: THE FLICKER, with its cause.** Andrew, 8:20 PM, both tickers on 3.12: "still flickering".
- **Measured** on 192.168.4.84 (3.12, wire found, 8 shades, 130 ns): panel redrawn 202 times a second, one redraw in 30 took twice as long;
  a picture takes 12 ms to draw. So not a slow Pi and not the settings.
- **Cause, from the LED library's own guide** (hzeller/rpi-rgb-led-matrix `optimized-kernel/README.md`, read from a clone Dec 22): on a Pi 3 /
  Zero 2W the kernel hands GPU-routed interrupts (Wi-Fi, SD, USB) round to every core, the LED core included (`bcm2836_arm_irqchip_spin_gpu_irq`);
  `isolcpus` / `irqaffinity` do not stop that, only their patched kernel does. A Pi 4 (the bar ticker) does not have it. Every interrupt on core 3
  stalls the refresh thread and shows as flicker. The guide's cure: their prebuilt "optimized kernel" (6.18.24, files on mega.nz) or their
  ready-made Pi 3 image, plus `isolcpus=domain,managed_irq,2,3 nohz_full=2,3 rcu_nocbs=2,3 irqaffinity=0,1 idle=poll`, governor performance,
  `echo 3 > /sys/devices/virtual/workqueue/cpumask`, `force_turbo=1`, and `--led-limit-refresh`. NOT DONE: a third-party kernel on gift night.
- **What 3.13 does instead (the library's other remedy):** the panel is HELD at 100 redraws a second (`refresh` 100 = limit_refresh_rate_hz) with
  pulses twice as long (`pwm_lsb` 130 -> 260), so every redraw has about 4 ms of slack and a stall no longer changes the brightness; by the
  measured timings (3.9 ms of clocking + 32 x 255 x lsb) the picture is as bright as before (21%). cfgv 5 moves untouched settings (0 / 130) over.
  The bar ticker, five panels wide, works out to about 100-120 redraws a second too. Advanced: Steady 100 (usual) / 120 / 150 / as fast as it can.
- The bottom line keeps step with the held rate: `SwapOnVSync(canvas, beat)` puts it up on every 4th / 3rd / 2nd redraw = 25 / 33 / 50 dots a
  second (`SPEEDS`, Slow / Normal / Fast), each step exactly as long as the last.
- `tp_draw.calm()` at start (what a running system allows from that guide): governor performance, work queues and movable interrupts on cores 0-2.
- The redraw rate is now timed 15 swaps at 20 s and every 10 min (30 swaps every 2 min paused the bottom line).
- NOT SEEN ON A PANEL. If it still flickers: the remaining steps are the guide's kernel line (one `sed` on /boot/firmware/cmdline.txt, then a
  reboot), then its patched kernel / image, or a Pi 4.

**3.12 (Dec 22, about 4:20 PM), by the chat with the key. 3.11 was signed and released at 3:49 PM (checked first by installing it with the 3.8
updater into a scratch DATA and drawing all 66 screens from the installed copy; both tickers took it).** Andrew on 3.11, scoreboxpi2 (192.168.4.95: wire
FOUND by the bonnet check, `mapping_now` adafruit-hat-pwm, 8 shades, no power dips): "flickering still there, but it seems better"; "the NFL font looks
good, but NHL / college looks to be a different font"; "update ticker speed". 3.12:
- **One letter size per line, whatever the league.** "Biggest that fits" put short lines (DET -3.5, 4:31 3RD) in h10 and longer ones (MSU -12.5,
  12:10 2ND, FINAL SAT) in h8. `fit()` now tries shorter words in the big letters before smaller letters; `pre_rows()` (both layouts): every row h10, a long
  line goes on two rows (MICH / -21.5) and AT gives way; big logos draw at 38 before any game that has a line; medium status uses the whole gap;
  FINAL / SAT on two rows; "1ST INTERMISSION" = 1ST / INT.
- **Bottom line: Slow / Normal / Fast** (`speed`, `SPEEDS` 28 / 42 / 60 dots a second; Home, under Bottom line), and `creep()` moves it a whole number
  of dots, the same every picture (it was time x 42 as a float: 1, 1, 2, 1 dots, which shimmers). A Pi that cannot draw in time takes 2 dots a picture.
- **Flicker, measured instead of guessed:** `Panel.measure()` times the LED library's own redraws (30 swaps) 20 s after start and every 2 min:
  state `hz` = (usual, slowest), `draw_ms`; Status says "Panel redrawn N times a second (slowest M); a picture takes K ms to draw", and warns if
  `isolcpus=3` is missing. Settings > Advanced: "Steady: 200 / 150 / 120 / 100 a second" (`refresh`, the library's limit_refresh_rate_hz; default 0,
  kept through Erase). NEXT: read `hz` from http://<ticker>/s, pick the default from real numbers (a held rate dims the picture by held / usual).
- Bar ticker for comparison (bar-ticker/ticker.py `open_matrix`): Pi 4, Triple Bonnet = mapping "regular" (hardware-timed), 8 shades, 130 ns, dither 1,
  no isolcpus. The mini has the same on paper; what differs is a Pi 3B+ drawing 42 pictures a second beside the LED thread.
- Andrew's other ticker "just stays on full screen": it is on Logo size Big (games fill the screen, no bottom line). Medium is what .95 has.
TWO CHATS ARE PUSHING TO main. Pull before every change; only the chat with the key can release (`pi/release.py KEY`), and before publishing it
installs the package with the previous version's updater and draws every screen from the installed copy.

**3.11 (Dec 22, about 3:50 PM): READ FIRST. The signed 3.10 was PULLED (`pi/release/` holds the signed 3.8 again).** 3.9's letters use board/h12.fnt and
h14.fnt, but `release.py` and install.sh only carried h8 and h10 (this chat's mistake), so 3.10 as packaged would have failed on every screen with those letters
(trivia, news, STARTING ...). 3.11 = 3.10 + both files in the package and in install.sh, `_dots` falls back to a smaller letter instead of failing, and
test stage 1b. **3.11 is on main but NOT SIGNED: the chat with the key should run `pi/release.py KEY` and push `pi/release/`.** install.sh on main is good now.
Andrew at 3:39 PM: BOTH Pi tickers flicker (the second was on "No wire" just then); video looked at, whole picture correct, no missing rows.

**3.10 (Dec 22, about 3:45 PM): 3.9 below plus a steadier picture, SIGNED AND RELEASED (`pi/release/`).** Two chats were working at once: this one
(has the release key on Andrew's laptop, the test rigs) and the one that wrote 3.9 (no key). Andrew here: "the board is flickering some" and the text is
"very hard to read". Read from the lit ticker (scoreboxpi2, 192.168.4.95) at 3:35 PM: **still 3.5**, `pwm_bits` 9, mapping adafruit-hat-pwm, brightness 55,
no power dips logged: none of 3.6-3.9 had reached a panel yet. 3.9 passed every Pi check here, including the ~100,000-screen overlap test, as pushed.
- `pwm_bits` default 11 -> **8**, what the bar ticker runs on the same panels (`SMOOTH["normal"]` in bar-ticker/ticker.py; dither 1 and 130 ns were
  already the same). Rough sums for 128x64 on a Pi 3B+ at slowdown 2: 11 shades is ~75 pictures a second (visible flicker), 9 ~170, 8 ~235.
  cfgv 4 brings 9 and 11 down to 8 once; Settings > Advanced > Picture: Steady (8, the usual) / Best shading (11, can flicker) / Steadiest (7).
  NOT YET SEEN ON THE PANEL. If it still flickers: Advanced > Signal: fast (slowdown 1), then a photo / the Status line.
- Version is 3.10, not 3.9, because 3.9 may have been put on a ticker by install.sh before it was signed (a signed 3.9 would then be skipped).

**3.9 (Dec 22, about 3:20 PM): crisp letters, and "Which games". Never released under this number: it went out inside 3.10.** (this chat had no key: run `pi/release.py KEY` on it, or
run install.sh on the ticker after `sudo sbt unlock`). Only run on a computer; all Pi checks pass.
- Andrew's photo of the first bonnet + P2.5 panel (scoreboxpi2 / 192.168.4.95: picture complete, E bridged to 8): "The font is terrible". The half-lit edge
  dots of the smooth Barlow letters glow on the panel and fill small letters in. `tp_draw.CRISP` now draws every size up to b18 in the dot letters h8 / h10 /
  h12 / h14 (board/*.fnt); "s10".."s13" = the narrow smooth letters, only as the last resort where nothing else fits; bigger letters and scores stay
  Oswald / Barlow with thinner edges (`_edge`). Pi-only redraw of h8's Y, 8 and 6 (`REDRAWN`), a degree sign, accents dropped.
- Andrew: "pick in the sports category live games, close games, standings ... not games that are already done". Setting `show` (list of `SHOW`: mine, live,
  close, next, done; default all but close; never empty), chips on Home under Sports and Mix, with Standings and College Top 25 beside them (the old
  switches). `featured()` / `wanted()` / `tight()` (within one score from about the second half). "mine" = my teams' games in any state, last results and team
  cards; with it off, their games count like anyone's. Test stage 1c.
- Flicker on the first video: mild; suggested Picture > Balanced, checking the wire line and Status. No answer yet.

**3.7 (Dec 22): phone page recovers if it opened while the ticker was restarting** (Andrew: "+ Add a team" showed no leagues: the
page had no settings yet, `S` null). `load()` retries every 4 s until it has them; "+ Add a team" fetches them first instead of failing.

**3.6 (Dec 22): pre-game line and over/under no longer run over big logos.** With 48 logos the middle is 31 dots; "OKC -1.5" /
"O/U 219.5" need 31-37 even in b10. `sports()`: a pre-game screen whose line or O/U won't fit in b10 draws its logos at 40 for that screen.

**First signed Pi release: 3.5 (Dec 22, `pi/release/`).** Andrew's Pi (installed 3.5 by install.sh) tapped "Check for an update now"
and reported "3.5 up to date": it reached GitHub and read the signed manifest. From now on: raise VERSION, commit, `python3 pi/release.py KEY`, push.

**3.5 (Dec 22): the phone preview draws round LED dots** (canvas `#shot`, `leds()` in page.html) instead of blown-up squares, because
Andrew judged the image by the preview ("not clear like my bar ticker"). No change to what the panel shows.

**3.4 (Dec 22), Andrew: "why can I only pick one thing for the bottom ticker", colour to Settings, single or double, "big play and close games".**
`bots` (list, default scores + weather + news; `bot` kept as its first item for old pages and small boards, "clock" only alone)
and `layout` ("line" = bottom line under weather / trivia / clock / medium-logo games as before, "full" = only under my team's game).
`build_strip` runs the parts in turn with a small square between. Home tab: Brightness, Screen (layout chips), Bottom line (multi chips);
Colour moved to Settings above Power plug. New alerts (Teams > More options, need `alerts`): `close` (other live games within one score late:
NFL/CFB 4th <5 min <=8, NBA/CBB last 3 min <=5, NHL 3rd <5 min <=1, MLB 8th+ <=1; college only with a ranked team; once a game, not if
already close when first seen) and `bigplays` (NFL/CFB 40+ yard plays from the scoreboard's last play, punts/kickoffs only if returned).
Tests updated (bots/layout in section 3). Only run on a computer so far.

**3.1 (Dec 21), Andrew: a shelf ticker, "bottom ticker and the main game if their favorite team is on, otherwise full screen just showing all the different sports".** `live` = "line" (default: my team's
live game via `sports(size=40)` plus the bottom line; kind "main"), "full" (old `hold`), "turns". Otherwise full screen, one sport after another (`featured` interleaves leagues): live, then football's
whole last week / the last day played for the rest (`fetch_past`), then upcoming. `pick` = [league, game id] from the phone (`/games`), back to automatic 30 min after it ends. Logos of EVERY team in
the followed leagues are fetched ahead (`every_team`, from the team lists). pwm_bits 11 = "Best shading" (was 9; judge flicker by eye on the panel). His bar's P2.5 128x64 panels (ICN2037) go into the
friend tickers: no program change.

**3.2 (Dec 21), Andrew: "ScoreBox is supposed to be a littler version for friends: easy to use, favorite team live games and previous games,
weather and trivia. Good logos. Changing internet made easy like the first version."** Compared with board/ (first version) and bar-ticker (owner's
control app: shows, alerts editor, karaoke, ParlayLabs, five looks; far too much for a gift). Changes:
- Extras start OFF and sit under Teams > "More options": grid, college_all, detail, standings, rankings, news, upsets, anim, soccer/golf/NASCAR.
  On by default: teams, team cards, live game + bottom line (`live` "line"), score flashes with animations, last night / last week, weather, trivia.
  A config without `cfgv` >= 2 (3.1 and older, small boards) gets those extras switched off once.
- Phone page back in the first version's order. Settings starts with Wi-Fi ("On the Wi-Fi called ...", from state `wifi`) and Move to a new Wi-Fi.
  Picture, power plug, copy-from-old-ticker, setup lock, colour order, signal, wiring and panel test moved under Settings > Advanced.
  "Pick a game" is now "Watch one game", under Brightness.
- Wi-Fi fixes from an independent review of the setup path: setup page keeps the ticker from leaving setup while someone types (pings /scan
  at most every 20 s while they touch the page); no auto-capitals or autocorrect on the typed name/password, and "Other" is there even if
  the scan list fails; a name picked from the list keeps its spaces; NetworkManager is asked to join again every 20 s while starting and every
  2 min when Wi-Fi drops (it gives up after one failed try); setup fallback after 10 min without Wi-Fi (was 30); "Move to a new Wi-Fi" removes
  the home profile from the card (flushed), /run and NetworkManager, and a start with no saved Wi-Fi removes any leftover one; config saves
  under one lock; the restart worker always quits; the "nothing downloaded for 45 min" restart only if something downloaded since this start;
  a version is confirmed by the render loop after 2 min (so setup-mode restarts no longer roll a good update back); data.sh keeps a damaged
  image as scoreboxticker.img.bad instead of deleting it. All covered by new checks in pi/test/run_tests.py (stage 11 now also has a router
  that refuses the first two joins).

**3.3 (Dec 21), Andrew: "Add news and stocks."** Both ON by default and in the simple set (assumed: general news with a choice of kinds, not only sports).
- Settings: `stocks_on` (True), `stocks` (["^GSPC","^DJI","^IXIC"], up to 12, `tp_data.clean_symbols`), `headlines` (True), `topics` (["top"]; also "sports",
  "business", "tech", the keys of `tp_data.NEWS`). `mode` gained "news" and "stocks"; `bot` gained "stocks" and "news". The old `news` switch is still "Team news" under More options.
- Stocks: Yahoo's chart feed exactly as the bar ticker asks it (`/v8/finance/chart/SYM?range=1d&interval=1d`, browser-like User-Agent, query1 then query2), one symbol at a
  time with a 0.3 s pause. Every 2 min inside trading hours, 5 min when only coins are trading, 15 min otherwise; 5 min after a failure. A 404 / "no price" marks the symbol
  wrong (state `stocks_bad`, shown on the phone page); when Yahoo cannot be reached the last prices stay up to an hour, then the screen is skipped (never old prices shown as new).
  Screen `stocks` (3 a page, green / red arrow and percent, "MARKET CLOSED" in the corner); in Mix one page a round.
- News: `fetch_headlines(topic, leagues)` tries each feed of `NEWS[topic]` in turn: Google News RSS, then NPR, then BBC (sports: ESPN's league news lists, then ESPN RSS, then
  Google). `parse_feed` is a small regex reader (RSS and Atom, CDATA, entities; the outlet from `<source>` or the " - Outlet" tail). Every 20 min. Screen `headline`: biggest
  letters that fit down to Barlow 11 (the dot font's lower case is unreadable, so it is not used); a headline too long for the screen gives its turn to the next (`news_pages`),
  or is cut at a word with "..." if every one is long. In Mix two headlines a round. Bottom line: outlet in gold, headline in capitals.
- Phone page: Home has six buttons (Mix, Sports, Weather, Trivia, News, Stocks); Screen tab has STOCKS (switch, list with price, one-tap S&P 500 / Dow / Nasdaq / Bitcoin,
  type a symbol) and NEWS (switch, four kinds); Bottom line has Stocks and News. State adds `quotes`, `stocks_bad`, `stock_picks`, `stock_names`, `max_stocks`, `all_topics`.
- `pi/check.py` has new lines: stock prices, a wrong symbol, and every news feed by host. **NOT YET RUN AGAINST THE REAL YAHOO OR NEWS FEEDS**: none can be reached from the
  cloud workspace (and the page-reading tool is refused by them), so the parsers were written from the bar ticker's working code and the feeds' known layout, and tested
  against `fake_espn.py` stand-ins (plus 300 scrambled feeds and quotes). First thing after updating a Pi: run check.py and read those lines.
- Yahoo's feed is unofficial (no key, no promise); if it ever stops, the stocks screen just drops out and Status says why.

**Left to do**
1. First real run: does install.sh build the LED library (three ways are tried), do the panels light, refresh and colours, hotspot + pop-up page on an iPhone, unplug test, overlay really on (`findmnt /`).
2. ESPN pages: checked live Dec 21 (above). Not yet seen: a game in progress (last play, bases, alerts), soccer, how golf / NASCAR rows look.
3. The bonnet feeds the Pi through a 1 A diode (Adafruit advises separate power): watch Status for "power is low".
4. First signed release (`pi/release.py`, Andrew's laptop). Until then "Check for an update" says none has been published.
5. Not built: Formula 1, WNBA / women's college, halftime or pre-game shows, play-by-play history, buttons (there are none on the Pi; address and PIN show at power-up).
6. `test/run.sh` with the Ubuntu MicroPython package (1.22): stages 2g (updates) and 4b (PIN) fail before and after this work
   alike, everything else passes. Probably that older MicroPython; not proven. Run it once with the build named in that file.

## WHERE THINGS STAND (Dec 18, 2026) -- read this first
- **v2.16 (Dec 29, 2026): what could come over from the Pi version, and the board's storage is kept from filling up.**
  Andrew asked "how far we can take the interstate for updates from pi and image quality", was given three groups
  (comes over easily / needs testing for memory / stays Pi-only) and said yes to the first, "for interstate only"
  (`pi/` untouched). In it:
  - **No PIN unless they pick one** ("No, I dont want a pin"): `save_wifi` takes an empty PIN and clears an earlier one;
    a PIN that is not 4 digits saves nothing at all. `setup.html` says "(you can skip this)".
  - **Who won** (as Pi 3.17): big logos = an arrow in its team's colour beside each stacked score (`Gfx.arrow`), the
    scores sit 5 dots towards their team (three figures now use h14: d18 is 29 wide and there are 27), the bar for the
    team with the ball moved with them; once final the loser's logo is dimmed to a third (`Gfx.fade`, viper) at both
    logo sizes. `tk_screens.lost(game)`. The demo site draws the same (`demo.src.html` g.fade / g.arrow; still 15 of
    15 scenes dot for dot).
  - **Medium logos, so the bottom line runs under the games, is the usual look** (as Pi 3.19): `DEFAULT["logo"] = 40`,
    new `cfgv` 1, and ONCE on a board with saved settings (`load_cfg`, `MOVED`): logo 48 with a bottom line on -> 40.
    Big picked again afterwards stays. No bottom line: big logos stay. NOTE: on the Interstate Andrew chose 48 on
    Dec 19 for the look of the logos; he was told plainly that every Interstate changes to medium with this update and
    that "Big (full screen)" on the phone page brings it back. Every team's logo is fetched again in the 40 size.
  - **A team out of season is left off My Teams** (as Pi 3.19): `App.in_season(t)` = playing, a game within 35 days,
    or one in the last 4 days (its own page's game, or its last result); `teams_now()`; no My Teams screen with nobody on it.
  - **Looks for an update right after a new Wi-Fi** (as Pi 3.20): `save_wifi` leaves `upd_check` = "wifi", which the
    existing `update_at_start` acts on after the next successful join (not when automatic updates are off).
  - **Close-game alerts** (as the Pi's): `tk_data.late_close(lg, detail, margin)` reads ESPN's short line
    ("4:32 - 4th", "45.3 - 4th", "3:21 - 2nd Half", "Bot 9th"); `check_close` flashes CLOSE GAME once for someone else's
    game in its last minutes within one score (colleges: a ranked team in it), only games first seen before they got
    close. Setting `close` (default on), switch on the phone page under the upset alerts.
  - **STORAGE, found while doing the above and the most important part.** Until now every logo ever fetched stayed on the
    board for good. The board's filesystem is 2 MB (Pimoroni's i75w_rp2350 image: firmware to 0x1013b000, filesystem from
    0x10200000, read from the .uf2), a saved logo takes 8 KB of it at either size, and an update downloads the new files
    next to the old ones (about 260 KB). So after roughly 150 logos a board could no longer take an update, and a full one
    cannot save its settings either; six leagues with college basketball get there in a few weeks. Nothing could have
    fixed that from here afterwards. Now: `fs_free()` (os.statvfs, kept 10 minutes; "Storage free N KB." in the Status
    line), `tidy_logos()` clears logos not needed by any game held now (the other logo size first) when less than 420 KB
    is free, up to 520; never today's logos; with only today's left and under 320 KB no more are fetched for 10 minutes
    (a badge stands in); never more than 170 logos whatever the board reports; 120 if the free room cannot be read; not
    in a new version's first two minutes (prev/ is still there then). `tk_update.make_room` clears logos before a
    download if the files would not fit. **A board that is ALREADY too full to download 2.16 cannot be helped by it:**
    ask Andrew what his own Interstate's Status line says ("N logos saved") and whether it reached 2.16.
  - **New file `board/tk_more.py`, on purpose.** in_season / teams_now / check_close / fs_free / tidy_logos /
    room_for_logo live there (App has one-line methods that call them). main.py is the biggest file the board compiles
    when it starts and that is when memory is tightest. Smallest memory the program starts in, 64-bit desk build
    (about twice the board's numbers), test order / the board's own order: 2.15 370 / 368 KB; 2.16 with everything in
    main.py 398 / 377 KB; 2.16 as released 381 / 372 KB. Found because the release check below failed at the rig's
    400 KB with the first cut. KEEP main.py FROM GROWING: put new things in tk_more.py (or another small file).
    If 2.16 could not start on a board, `tk_boot` puts 2.15 back after 3 tries and never installs 2.16 again.
  - **Released Dec 29, 3:15 PM:** code `8cbe060`, signed manifest `e879b68` (23 files, 239 KB). Release check, the Pi
    way, new for the board: 2.15's own files from git (`4697ca0`) in a scratch folder with a 2.15 board's settings
    (logo 48, PIN, teams); ITS updater, with the real public key, against the stand-in GitHub (`test/out/rel/real`,
    `which` = real) serving the really-signed manifest: "installed 2.16, restarting", tk_more.py listed as added. The
    installed copy then ran 150 s at the rig's 400 KB: no error, logo 40 / cfgv 1 / close on, PIN, teams, town and
    brightness kept, old files and start counter gone after two minutes. Then GitHub asked the way a ticker asks:
    2.16, signature matches the key in tk_update.py, all 23 files at the commit match their fingerprints.
    (A stand-in server left running from this check made one whole-suite run end "exit 1": kill it before run.sh.)
  - Tests: new `test/t_216.py` (stage 2i) covers all of it; whole `test/run.sh` passes; new screens on
    `out/sheet_screens_e.png`. Desk-build memory in use at its highest: 268 KB against 254 KB before (64-bit; about half
    of that difference on the board).
  - NOT seen on a real board: any of it. In particular `os.statvfs("/")` on the board (if it fails the count rules take
    over), the look of the dimmed logo and arrows on the P2 panels, and how long the 40-size logos take to come back.
  - The other two groups (bottom line taking turns, several games a screen, stocks, news, team schedules; and what
    stays Pi-only) were NOT done: each needs memory testing on a real board. Image quality: the software side already
    matches the Pi (same dot letters, same logo trimming and shrinking, 10-bit driver); the rest is the panel (two P2
    64x64 with a seam against one P2.5) and the 3 A plug. Suggested test, not yet done: an Interstate on a P2.5 panel.
- **v2.15 (Dec 22, 2026): game states between the logos are whole words.** Found in the new-user walk-through (see Pi 3.8
  above): the board cut words where the Pi wrote over logos: "2ND HAL" in every college basketball game, "HALFTI" at every
  halftime with big logos, "1ST&GO", "4TH&INC", "INTERMI", "BOTTO", "POSTPO"; medium logos lost the inning ("BOTTOM ").
  `tk_screens.tight(g, t, room)`: as it is when it fits, else shorter a step at a time (`SHORT`: HALF, 2ND, INT, SO, DELAY,
  PPD, BOT, 1ST&G, 4TH&IN), cut only at the very end. "END OF 3RD" reads END / 3RD. Test: `test/t_tight.py` (run.sh 1e).
  Nothing else in `board/` was touched (pyflakes: four unused imports, left alone on purpose the day the gifts go out).
- **v2.14 (Dec 20, 2026): logos no longer flip to their badge; channel names shortened cleanly.** Andrew: a logo
  flipped back and forth with its stand-in badge. A logo load that hit MemoryError showed the badge for that frame
  and the logo the next (worse since 2.12's 34 KB reserve). `Gfx.logo` now reads into four fixed buffers made at
  start-up (`slots`, `lgs` = path -> slot, least recently used is reused), so drawing never allocates. Channel:
  "NBA LEAGU" -> `tk_screens.tv_name` (whole if it fits, else TV_SHORT aliases like LG PASS / NBA LP / NFLN / BTN /
  FDSN, else the network's first word, else nothing; never a cut word). `tk_data` keeps 24 letters of the channel.
  Power plug choice moved from Home to Settings. Tests: `test/t_tv.py`.
- **v2.13 (Dec 20, 2026): power limiter, default brightness 75.** Andrew: 100% looks clearly better but flickers on
  his 5 V 3 A USB-C supply (the voltage sags). `tk_gfx.show()` now adds up each picture's light through the panel
  driver's 2.2 gamma (`_load`, viper) and, if it is more than the plug can give (`FULL_A` 8 A for both panels full
  white is an estimate, `BOARD_A` 0.3), turns that picture down just enough; recovers +3/256 per frame. Phone page,
  Home tab: "Power plug" 2 A / 3 A (default) / 4 A / separate panel power (0 = no limit). New default brightness 75
  (existing settings keep theirs). Test: `test/t_power.py`. If a 3 A ticker still flickers, FULL_A is too low.
- **v2.12 (Dec 20, 2026): logos stopped after 6 on 2.11 — memory.** Unpacking a 96-dot PNG needs a 32 KB window
  in one piece (MicroPython's deflate refuses a smaller window for these pictures, tested 13/14), which a board that
  has run a while seldom has. Now `tk_logo.reserve()` sets 34 KB aside right after the start-up update check and
  hands it over just before each unpack (`_release()`), then takes it back. Secure connections (weather warnings)
  borrow it too (`tk_net.before`/`after`). The picture is also read twice (find the border, then shrink row by row
  with two target rows added up at a time), so no full-size copy of it is ever held.
- **v2.11 (Dec 20, 2026): logos drawn the way the big bar ticker draws them.** Andrew: the bar ticker's logos look
  "night and day" cleaner. `tk_logo.png_to_lg` now: downloads at twice the shown size (96 for 48, 80 for 40), trims
  the empty see-through border, shrinks with a coverage-weighted average (smooth edges blended onto black, details
  kept), colour x1.25, and only a small lift for dark colours (a third of the way to 230, hue kept; the old full lift
  turned the Cavs pink). Near-black stays off. It is async and pauses every couple of rows so the bottom line keeps
  scrolling. Old logos are wiped once (marker `logos/v5`) and fetched again. Tests: `test/make_logos.py` repeats the
  same arithmetic on the desk computer and `t_logo.py` must match it dot for dot.
- **v2.9/2.10 (Dec 20, 2026): logos fully on the panel, "No logos" choice, live games never wait.**
  Andrew's photo: right logo cut off at 48 -> logos at 0 and W-48, middle column 48..80 (football down "2ND&10"
  when too wide). "Add no logo option": Logo size select now Big (48) / Medium (40) / No logos (team names);
  `logo` 0 -> `scr._sports_text` (team abbreviation in team colour h14, score d24/d18 under it, bottom line kept)
  and sets `logos` False so nothing is fetched. After switching to 40 the board had only 30 logos and 81 to get,
  and live NFL / college basketball were missing from the big screen: other teams' LIVE games now always show
  (badge until the logo arrives); only upcoming/finished ones wait for logos. Logo downloads faster: no
  `scoreboard` try for colleges (ESPN has none: every one was a 404), and a pass with nothing else due fetches
  a logo too.
- **v2.8 (Dec 20, 2026): 48-dot logos, 40 as a choice.** Andrew saw a mockup (32 / 40 / 48, drawn in the laptop
  browser from real ESPN logos and board/*.fnt) and chose 48, "40 ready as well". Setting `logo` (48 default,
  40) on the Home tab ("Logo size"); `scr.LOGO` set in `set_bright`. Files `logos/<dir>_<key>_<size>.lg`, fetched
  at that size (`h=%d&w=%d`); old 32 logos cleared once (marker logos/v4); `tk_logo.MAX` 48, deflate window 16 KB.
  48 layout (`scr.sports`): logos at x -2 and W-46, y 10 (2 dots clipped at the edges); middle column 46..82:
  away score (top, = left logo) and home score in d18 (h14 if it does not fit), FINAL / day or the live clock
  and period (football: period takes turns with down and distance every 2.5 s, red in the red zone), gold bar
  under the score with the ball, blinking live dot; pregame: AT, favourite, spread, O/U, total, channel; top
  right = start day+time before a game, otherwise the time of day. No team names (logos, or a round badge in
  team colour with the letters while a logo is missing). No bottom line under games at 48: it runs under
  weather / trivia / clock instead ("Bottom line on every screen" switch hidden); the wait-for-scroll hold is
  off. 40 layout (`_sports40`): logos at 0 and W-40, score across the middle (h14 for 3-digit basketball),
  bottom line kept. Desk snapshots 41/42 show 40. Demo mirrors 48.
- **v2.7 (Dec 20, 2026): smooth bottom line, stronger colours, standings in full.** Andrew's video: the bottom line
  crept and paused for a second or two at a time. Cause: v2.3's logo checks (`has_logos`, `logos_missing`,
  `fetch_one_logo`) asked the board's file system about every logo of every game, many times a pass (os.stat on
  flash, a few ms each, hundreds per pass). Now one in-memory set (`App.logos_have()`, from os.listdir once,
  added to on each save; `have_logo`, `logo_count`). Logos looked dark in person (Celtics green, Pistons navy
  near black once dimmed): `tk_logo` now lifts any colour whose strongest channel is under 230 to 230, same hue;
  `team_rgb` does the same for team-coloured text (greys left alone). Old logos cleared once (marker logos/v3)
  and fetched again. ESPN's `500/scoreboard/` logos tried first (Andrew asked; for the teams compared they are
  the same picture as 500-dark; colleges have none, falls back). My Teams: real standings were cut off
  ("5th in National Football Conference"); `short_stand` now maps to 5TH NFC / 1ST CEN / 16TH EAST / 15TH BIG 10;
  standing right-aligned, record just before it (lined up when everything fits), "Red Wings" -> WINGS.
  Andrew also asked what font the BIG bar ticker's bottom line is: Barlow Condensed / Oswald (its build-plan).
- **Demo artifact (Dec 19, 4:27 PM)** e6fbf2d1-6c91-4871-8a9b-b9fca6c132b0 updated to the v2.6 demo/index.html
  (version 1797715624-8790, title "ScoreBoxTicker demo"). It had still been the v1.17 copy. Screens match the
  board in all 15 desk scenes; the demo's rotation does not do waiting for the scroll / logos or last week.
- **v2.6 (Dec 19, 2026): last week for NFL AND college football; basketball (NBA, CBB) stays last night**
  (Andrew: "And college football but basketball can be last night").
- **v2.5 (Dec 19, 2026): last week for the NFL only** (Andrew: "Only for nfl keep longer"). College dropped.
- **v2.4 (Dec 19, 2026): last week's football.** Andrew: "Last week for nfl or college football". The league pages
  only keep finals for 30 h, so on a Saturday there were no NFL finals. Now every 6 h (`due["pNFL"]`, `["pCFB"]`)
  it reads the last game day's page, `scoreboard?dates=YYYYMMDD` (NFL: last Sunday, CFB: last Saturday, never
  today), finals only (`_Sink.only_final`, up to 16), into `self.past`. Checked live: Dec 13 NFL = 13 finals,
  Dec 12 CFB = 5. `featured()` adds them to the rotation only when no game is live (mine or others); they show
  "FINAL SUN" etc. Logos fetched ahead like any game (`logo_order`). Not on the bottom line. Rotation cap 14 -> 20.
- **v2.3 (Dec 18, 2026, ~11 PM): no square boxes.** Andrew: "how do we confirm any game that day or tomorrow
  have logos. I don't want to see square boxes." (1) `logo_order()`: logos are fetched for EVERY game held (my
  teams, their last results, live, then today/tomorrow soonest first), not just the 14 featured. (2) Other teams'
  games go on top only once both logos are saved (`has_logos`, in `featured`). (3) My teams' games always show;
  while a logo is on its way a round badge in team colour with the letters (`scr.badge`) replaces the square.
  (4) Status line: "N logos saved, every game today and tomorrow has its logos" or "M still to get".
- **v2.2 (Dec 18, 2026, ~6 PM): looks after itself.** Andrew asked what can be done about the memory (it cannot
  be added to: the Interstate 75 W's RP2350A has 520 KB and no extra RAM chip) and said yes to a self-restart.
  `App.watchdog()` runs after every data pass, straight after gc.collect(): restarts (`self_heal`, writes
  heal.txt = count|time|why, shows ONE MOMENT / RESTARTING) when free memory has been under 40 KB for 5 passes
  and 3 minutes; or 6 downloads in a row failed with OSError 12 (`tk_net.oom`, any answer resets it); or 4
  weather-warning checks in a row had no room (`nws_oom`, about an hour); or nothing has answered for 45
  minutes (`tk_net.last_ok`). Never in the first 10 minutes, never before a new version is confirmed, not
  within 2 hours of the last one (30 minutes for the memory case). Status line now shows memory measured right
  after a tidy-up (`self.mem`; the old figure included rubbish not yet cleared, which is why it once read 35 KB)
  and "Restarted itself N times; last: when, why". Also: uptime now comes from `App.uptime()` (ticks), not the
  clock, which jumps years when first set and made "running for 2 minutes" true at once. Desk test: stage 2h
  (test/t_heal.py). On the real board 2.1 had 114 to 176 KB free with all six leagues on a busy Friday evening.
- **v2.1 (Dec 18, 2026, ~4:40 PM): memory diet, after 2.0 ran on the real board.** 2.0 installed through the
  board's own updater (run from Thonny's prompt with `asyncio.new_event_loop()` first: an interrupted app leaves
  its tasks and tk_net's lock behind, and a check started without that hangs). On the board 2.0 showed: no
  download problems, 5 of 5 team records (was 1 of 5), logos arriving steadily, and "Check for an update now"
  from the page -> restart -> "up to date (checked 3:45 PM)": the start-up check reaches GitHub.
  BUT 40 minutes in, on a busy Friday: "Memory free 35 KB", weather warnings failing with OSError 12, and two
  saved logos (CIN, ALA) drawn as squares. Cause: each game held costs about 1.5 KB (3.2 KB on the desk build)
  and a busy day held 80+; and `Gfx.logo` gave up on a logo for the whole session after ANY error.
  Fixes: (1) a league page keeps only games that can be shown (live, starting within 30 h, or over within
  30 h; needs the clock set) and at most 16 (colleges 12) -- "my" teams' games still come from their own pages;
  (2) Game/Side defaults live on the class, the date string, team name, usual logo path and (for other teams)
  the last play are not kept; (3) the bottom line holds each game itself (`(game, width, 1)`) instead of five
  word pieces per game, drawn by `scr.strip_parts`; `scr.strip_text(app)` gives the words for tests;
  (4) `Gfx.logo`: MemoryError = try again next frame; any other failure = look again after 30 s
  (`no_logo` is now a dict of times); (5) logo fetch also tries `500/scoreboard/<team>.png`.
  PROVEN ON THE BOARD: at 4:49 PM "Check for an update now" (sent from the laptop to the ticker's page) took it
  from 2.0 to 2.1 by itself: restart, signed download from GitHub, install, restart, about 2.5 minutes. That is
  the first complete Wi-Fi update on the new path. 14 minutes later its Status line read "Memory free 114 KB.
  5 of 5 teams' records loaded. 42 logos saved. No download problems." (2.0 at the same point: 35 KB free and
  weather warnings failing). NOT yet seen: the 3-5 AM automatic check, a full day's run, and the colours and
  logos judged by eye on the panel (ask Andrew for a photo and which Colour setting he likes).
  The ticker's page answers on http://192.168.4.65 (no PIN set on Andrew's board); `/s` gives the status JSON.
- **v2.0 (Dec 18, 2026, afternoon): the full review Andrew asked for** ("complete review ... make this clean ...
  only got a couple days left ... needs to be absolutely perfect", they are gifts he cannot troubleshoot).
  WHAT WAS WRONG (found on his real board over USB and by reading the code):
  1. *Secure connections ran out of memory* after the ticker had run a while (OSError 12). That is why only the
     first team's record loaded, logos went missing (the team-colour square is the stand-in) and "Check for an
     update" said could not reach GitHub. Tested from the board's prompt: site.api.espn.com, a.espncdn.com and
     api.open-meteo.com all answer 200 on a PLAIN connection (port 80); raw.githubusercontent.com and
     api.weather.gov answer 301 (secure only). So `tk_data.TLS = False` now: scores, logos, weather and the town
     lookup go plain (almost no memory). Only weather warnings (every 10 min) and updates still go secure.
  2. *Starvation*: `tick()` does one download per pass in a fixed order and logos and the update check were last,
     so busy score nights held them off. Now: confirm and the update request come first, and logos take every
     other turn. `fetch_one_logo` returns True when it used the turn; a team is tried again once ESPN's page
     names its picture (`mark`), and connection failures retry every 2 min up to 6 times.
  3. *Updates*: the check now runs right after a restart, before anything else uses memory
     (`update_at_start`, asked for by the file `upd_check` written just before `reset()`), for both the phone
     button and the 3-5 AM check (so the ticker restarts once a night when auto-update is on). Ticker shows
     CHECKING FOR AN UPDATE / UPDATING TO VERSION x / UP TO DATE / NO UPDATE + reason. Not started until
     the running version is confirmed (so a restart never counts as a failed start of a new version).
     `tools/release.py` now signs BEFORE writing: a missing key no longer leaves an empty manifest.sig
     (that happened to the 1.21 release: main had an empty .sig for a while; harmless, tickers just said
     could not reach GitHub).
  WHAT CHANGED ON SCREEN:
  - Letters: X11 Helvetica Bold dot fonts (hand-drawn per size, from Debian xfonts-75dpi; notice in
    tools/fonts/COPYRIGHT) replace the thickened DejaVu he "was not loving". Files h8/h10/h12/h14 (all letters)
    and d18/d24 (digits only), format TKF2 = one bit per dot, 7 KB in all (was ~35 KB), so fonts are no
    longer freed before secure connections. `g.ftext(s, x, y, c, k)`: y is the row capitals start on.
  - Sports screen: league (gold) and the TIME OF DAY (grey) on the top line "like weather" unless the bottom
    line is the clock; names bold under the logos; score in d24 (d18 when either side has 3 digits); under it the
    game clock (green, blinking red dot), then down and distance, then ball spot; FINAL / FINAL SAT in grey.
    Gold bar under the score of the team with the ball. Before a game, down the middle: AT, day (if not today),
    start time, spread, O/U, channel.
  - Bottom line: bold (h10); team names in their own colours, scores white, live clock green; "AT" not "@".
    Weather on the bottom line and the weather screen's days ahead have little sun/cloud/rain/snow/storm pictures
    (`scr.mini`). A strip piece with colour None is a picture.
  - Weather and trivia wait until the bottom scores have all gone by; until then the games keep taking turns
    (render loop: `cyc`, `self.lap_done`; gives up after 90 s).
  - Trivia: "TRIVIA - CATEGORY" header, no countdown bar, no time of day (he asked for all three).
  - Logos (`tk_logo.png_to_lg`): hard edge (alpha < 110 off), near-black off, colours 35% further from grey.
    Checked against 14 real ESPN logos fetched in the laptop's browser: all are 32x32 8-bit RGBA; red+white
    logos (Red Wings) arrive pink and the stronger colour fixes that. Old .lg files are cleared once
    (`new_logo_style`, marker file logos/v2).
  - Colour tone (`tk_gfx.TONES`, setting `tone`, phone page "Colour": Cool / Natural / Warm, default Natural):
    his photos show the panel leaning blue-green (gold looks green-white). Natural = green x0.88, blue x0.80
    before the driver's gamma. NOT yet judged by eye on the panel: ask Andrew which looks best.
  - Brightness default 40 (was 60; he said it was a little bright). His own board keeps its saved setting.
  - My Teams rows in bold h8.
  STILL TO WATCH: the first Wi-Fi update from 2.0 to a later version on the real board; colour tone by eye;
  the demo's main loop does not mirror "wait for the scroll" (screens do match, 15 scenes checked).
- **v1.21 (Dec 18, 2026, ~2:45 PM): renamed ScoreBoxTicker everywhere** (Andrew: "Should be ScoreBoxTicker",
  chose Everywhere): start-up screen SCOREBOXTICKER, phone page and icon title, setup Wi-Fi ScoreBoxTicker-Setup,
  README, demo. Andrew is not sure about the trivia font (b12/b11/b10 crisp-thick, f14 big) -- to revisit.
- **v1.20 (Dec 18, 2026, ~2:45 PM): update shows progress; trivia header.** Andrew tapped "Check for an update now"
  and saw nothing happen. The phone page now polls /s every 4 s and shows Checking / Downloading / restarting, then
  reloads; the ticker shows CHECKING FOR AN UPDATE, UPDATING TO VERSION x, then UP TO DATE or NO UPDATE + reason.
  Trivia: top line is now "TRIVIA - <CATEGORY>" (trimmed to fit) and the countdown bar is gone ("No time").
  Board still on 1.16 at this point, missing logos again: needs 1.19+ (logo retries). USB install suggested.
- **v1.19 (Dec 18, 2026, ~11:50 AM): logos retry.** Andrew's photo: DET vs WSH final, DET drawn as the solid
  team-colour stand-in square (no logo file). `fetch_one_logo` used to try each team once per power-on; a download
  that never reached ESPN (tk_net.get -> -1, usually ENOMEM) now retries every 2 min, up to 6 times
  (`self.logo_fails`). A real "no such picture" answer still moves on to the next source as before.
- **v1.18 (Dec 18, 2026, ~10 AM): update check retries.** The board updated itself to 1.16 over Wi-Fi (first real
  Wi-Fi update worked), but a 9:28 AM "Check for an update now" said "could not reach GitHub" with no reason.
  `tk_update.check` now tries the manifest and signature 3 times, 10 s apart, and if all fail adds the last
  `tk_net.errors` entry to the note, e.g. "could not reach GitHub (githubusercontent OSError(12))".
  Brightness: the Home tab slider already exists (5-100, default 60); offered a 35% default, no answer yet.
- **v1.17 (Dec 18, 2026, ~9:40 AM): short team names, Status line.** Andrew's photo of My Teams on the real board showed
  one row only ("MICHIGAN ST 4-8 15TH BIG 1", cut off). Names over 8 letters now use the abbreviation (MSU), plus
  FB/BB when a name repeats. Cause of the missing rows not yet known (board was unplugged from Thonny). Added a
  Status line on the phone page (Settings): free memory, how many teams' records loaded, and the last 4 failed
  downloads (tk_net.errors, including non-200 answers), so problems can be read from any ScoreBox without Thonny.
- **v1.16 (Dec 18, 2026, ~9 AM): renamed ScoreBox.** Andrew: "Just the ScoreBox. Not Scorebug". Start-up "SCOREBOX",
  setup Wi-Fi "ScoreBox-Setup", phone page title and heading ScoreBox; same score-box icon.
- **v1.14 / v1.15 (Dec 18, 2026, morning): out-of-memory fix, and the name Scorebug.** On the real board v1.13 failed
  every download with OSError(12) (ENOMEM): 32x32 logos are 3 KB each and the cache allowed 16. Fixes: logo cache
  4, gc.collect() before every connection, `tk_net.before` hook frees logos and fonts (reloaded from flash) before
  each secure connection, at most 24 games per league, free-memory line in Thonny's shell once a minute. After the
  fix: ESPN, the weather service and GitHub all work while running (free memory swings 58-168 KB). With the
  program stopped the board fetched the signed release from GitHub and `tk_update.signed()` returned True on the
  real hardware. Andrew picked the name **Scorebug** (TV score box) with a score-box icon: start-up screen
  "SCOREBUG", setup Wi-Fi "Scorebug-Setup", phone page title/heading, `board/icon.png` (48-colour PNG, 3 KB) served
  at /icon.png without the PIN as the Home Screen icon. v1.15 was the first version sent to the board over Wi-Fi.
- **v1.13 (Dec 18, 2026, ~1:30 AM): all 11 ideas, including signed Wi-Fi updates.** Andrew: "Do all of them.. Again
  wifi updates from Github, no way expose them to hackers to there internet?" Added:
  - Buttons: A tap = next screen (trivia: answer), A hold 1.5 s = next mode, B = phone address (as before).
  - Night: "Dim instead of turning off" (`night: dim` -> brightness level 20 during the sleep hours).
  - Message: phone page box + Today / 3 days / A week / Until cleared (`note`, `note_until`), first every round.
  - Countdown ("TONIGHT", "TOMORROW", "IN 3 DAYS") takes turns with the start time on upcoming games.
  - My Teams screen: record + standing from the team page (`standingSummary`, shortened: "1ST NFC N", "BIG 10").
  - Game-day colour: bottom-line divider and trivia timer in the team colour when one of my teams plays today.
  - Upset alerts (CFB/CBB, ranked team losing late to a lower/unranked team, and if it loses; only games seen live).
  - NWS warnings for the first town (`api.weather.gov/alerts/active?point=`; "...Warning" or Severe/Extreme),
    streamed with the Walker; new ones flash at once, then a turn every round. Switch on the phone page.
  - Weather: sunrise/sunset and "SNOW AROUND 3 PM" (Open-Meteo `sunrise,sunset`, `hourly=snowfall`) take turns
    on the condition line and join the weather strip.
  - This day in Detroit sports history: `board/history.txt`, 40 entries, each date checked against a source
    (MLB.com, NHL.com, NBA.com, Wikipedia, Pro Football Reference, msuspartans.com, etc.); one per round on its date.
  - Signed updates: `board/tk_update.py` (RSA-2048 PKCS#1 v1.5 SHA-256 check in pure MicroPython, public modulus
    in the file), `board/boot.py` + `board/tk_boot.py` (start counter; 3 failed starts -> restore prev/, write
    upd_skip; confirm() after 2 minutes), `tools/release.py` (manifest of sizes + SHA-256 pinned to a commit,
    signed). Files come from raw.githubusercontent.com/callis11/ticker-mini/<commit>/board/. boot.py and
    tk_boot.py are never replaced over Wi-Fi. **Private key: only on Andrew's laptop**,
    `C:\Users\calli\Downloads\ticker-mini-release-key\ticker-release-key.pem` (Claude deleted its copy). To release,
    Claude needs that file (stage it from the laptop or have Andrew attach it). Test `t_update.py` (stage 2g):
    old version, forged signature, tampered file, good install, rollback after 3 failed starts, skip, confirm.
  - Logo unpack retries in a minute on MemoryError instead of giving up until restart.
  - Loaded onto Andrew's board Dec 18 ~8 AM by Claude via Thonny (all 21 files from Downloads\ticker-mini-v1.13);
    soft reboot ran 85 s with no errors. Not yet confirmed: the new screens on the panel, and "Check for an update
    now" saying "up to date" (that would prove the signature check works on the real board).
  - Not ported to the demo yet: note, My Teams, warnings, history, upset alerts, countdown (the demo still matches
    the board dot for dot on its 15 scenes).
- **v1.12 (Dec 18, 2026, ~12:20 AM): crisp thick trivia, scores centred.** Andrew on the real board: v1.11's
  9 px smooth trivia "doesn't look good but I like the thicker font like answer font"; scores "maybe center".
  Logos confirmed working on the real board (SEA/CBJ photo). Trivia now picks the biggest that fits: `f14`
  (14 px smooth, the answer font) then `b12`/`b11`/`b10` (FreeType's hinted crisp letters thickened by one dot);
  plain font only for the 3 longest questions. `f9.fnt` dropped. Answer screen says ANSWER where the category was.
  Scores: each centred in its half of the middle column with a grey dash between. Timer bar is 1 dot (y 63 / 52).
  Andrew saw it on the panel: "I like it". Compared Barlow Condensed (narrow, bigger long questions, softer
  edges) against it; his call: "just keep it". Stay on DejaVu Sans Bold.
- **v1.11 (Dec 18, 2026, after midnight): big logos, betting line and channel, last games, bar-ticker trivia font.**
  Andrew: "bigger if you can. Do we have last night and last week games and for favorite give spread over/under
  and time and channel" and "I like the bar ticker font for trivia, can it be the same for mini".
  - Game screen redrawn: both logos 32x32 side by side (ESPN combiner `h=32&w=32`, saved as `logos/<dir>_<key>_32.lg`),
    team names under them, scores (or the line) in the middle column; records under the names when there is no
    bottom line. Upcoming games show ESPN's line (`competitions/odds[0].details`, `overUnder`) and channel
    (score page `broadcasts[].names`, team page `broadcasts[].media.shortName`; national beats local).
    `tk_json` now reads lists of plain values (`"names": ["FOX"]`).
  - Last games: `tk_data.fetch_last` reads `/teams/<id>/schedule` (whole season, ~300 KB NFL) every 6 h and keeps only
    the newest finished game; finals seen live also count. Shown for 8 days ("FINAL MON" once older than 20 h),
    every other round in Mix, always in Sports. Last night's other games still show until about 20 h after start.
  - Trivia uses DejaVu Sans Bold (the bar ticker's "classic" face), smooth edges: `tools/make_font.py` bakes
    `board/f9.fnt` (questions, 10-dot lines, 5 lines max; every question fits) and `f14.fnt` (short answers);
    `board/tk_font.py` draws them with viper. Missing files fall back to the old font.
  - Logo unpacking uses a raw 8 KB window (the 32 KB zlib window failed in the 400 KB memory test).
  - Demo ported (fonts embedded by build.py); all 13 demo scenes match; new snapshots 31_ and 32_.
  - Loaded onto Andrew's board (Dec 18, ~12:12 AM) by Claude through Thonny on his laptop (COM7), from
    Downloads\ticker-mini-board. Before that the board was on an older version (no tk_logo.py, main.py 22.7 kB).
    Soft reboot: no errors in the first minute. Not yet confirmed on the panel itself.
- **v1.10 (Dec 17, 2026, about midnight): logos without stray dots.** Andrew, looking at the real board: "some seem
  to be off or extra picial on" and "i thought with p2 it was be even more clear but seems almost worse". Cause:
  Pimoroni's `pngdec` paints every pixel with alpha > 0 at full strength (pngdec.cpp, `if (a)`), so the faded
  edge ESPN's 20x20 resize leaves becomes a ring of bright stray dots. New `board/tk_logo.py`: each downloaded
  PNG is converted once (pure MicroPython: zlib via `deflate`, PNG unfilter; colour types 2, 3, 6) to
  `logos/*.lg` = w, h, then RGB blended onto black (alpha < 40 dropped, partial alpha scaled), and drawn with a
  viper blit straight into the frame buffer. Old `.png` logos on a board are converted on first use. Test
  `t_logo.py` (stage 1b) matches a desk-computer blend exactly and finds no lit dots outside the logo. P2 vs
  P2.5 does not add detail: both are 128x64 dots, so a logo is 20x20 dots either way.
- **v1.9: setup Wi-Fi open by default.** Andrew: "no code on setup. thought code was for app logn in". So
  `setup_lock` defaults to False (open Ticker-Setup, screen says THEN OPEN); the 4-digit PIN is only for the
  phone page. The lock switch stays in Settings for anyone who wants it.
- **v1.8: the setup Wi-Fi code can be switched off.** Andrew: "or can option for a password or leave it off".
  `cfg["setup_lock"]` (default True); phone page Settings tab "Lock the setup Wi-Fi with a code". Off = open
  Ticker-Setup network (`tk_net.ap_start` with no password); the screen then says THEN OPEN. Applies from the
  next time the ticker goes into setup (first setup is always locked, since the switch lives on the phone page).
- **v1.7 (Dec 17, 2026, about 11:50 pm): setup Wi-Fi password is a 4-digit code typed twice.** Andrew: "4 digit pin
  not password". Wi-Fi (WPA2) refuses passwords under 8 characters, so `ap_key` is 4 random digits repeated
  (e.g. 58205820); the setup screen shows "CODE 5820 TYPE IT TWICE" with the full password under it. An older
  8-digit key is replaced on the next setup. Separate from the 4-digit phone-page PIN the owner picks.
- **v1.6 (Dec 17, 2026, about 11:50 pm): fixes from a gift walk-through.** Andrew: "Let's review app as friend getting
  it as a gift". Walked the real program's setup page and phone page on a phone-size screen (desk rig). Fixed:
  (1) **clock was UTC if no ZIP was given** (ZIP is optional): setup and the phone page now send the phone's
  time zone (`tz`, seconds) and the board uses it until a weather town's time zone arrives; (2) the "Saved"
  page now says to scan the QR code; (3) dark team colours (Tigers navy, MSU green) made the dots invisible:
  the page now uses the brighter of the two colours. Open for Andrew to decide: default favourite teams are
  MSU/Lions/Tigers/Pistons (fine for Michigan friends, five to remove for others; trivia topics likewise).
- **v1.5 (Dec 17, 2026, about 11:30 pm): address and QR at every start.** Andrew: "If it get turned off should
  we flash the qr if they lost the app on phone". `App.show_link_at_start`: 30 s on every start; 2 minutes when
  the address differs from `cfg["last_ip"]` (a bookmark would be stale); cut short as soon as any phone-page
  request arrives (`tk_web` clears `link_start`). B/BOOT still show it for 15 s. Test `t_startlink.py` (2e).
- **Dec 17, 2026, about 11:40 pm: branch `claude/phone-tabs` MERGED into main (v1.4).** Andrew asked to "see the
  changes and if we can merge the work". That branch (another chat, 7:40-8:00 pm, entries below) had the tabbed
  phone page, up to 3 weather towns, the welcome box and Move to a new Wi-Fi / Erase everything, but only on the
  page and the demo. Merged with main's v1.2-v1.3 (PIN, setup-Wi-Fi password, NO WI-FI FOUND, TV delay, game
  view): the tabbed page now also has the PIN prompt (`api()` sends `X-Pin`), the TV delay slider and the game
  view wording, both in the Teams tab. **The board side those entries list as "still to do" is now done** in
  `board/main.py`: `places` (up to 3 `[place, town, lat, lon]`, the first mirrored into place/town/lat/lon,
  old one-town settings carried over, a town lookup and weather download per town, one weather turn each,
  `scr.weather` takes a town's weather and name), `welcomed` (address + QR stay up until OK; `forget` sets it
  back), `reset` (DEFAULT again, keeping `order`, `panel`, `ap_key`). Default teams from that branch kept: MSU
  football and basketball, Lions, Tigers, Pistons. Test `t_places.py` (stage 2d); all stages pass. The demo
  artifact (which the other chat had republished from the branch) was republished from the merge. Branch left
  in place.
- **Dec 17, 2026 (about 7:45 pm): tabbed phone page, on branch `claude/phone-tabs` (merged into main at 11:40 pm, see above).** Andrew
  asked for a first-time-user review, then "Fix everything. Make Michigan state, lions tigers pistons favorites
  and they can change out or add", then "Demo is fine for now". So: `board/page.html` now has four tabs along
  the bottom (Home: modes + brightness + a "Finish setting up" card until a team and a town are set; Teams;
  Screen: weather town, bottom line, trivia, sleep; Settings: test alert, restart (now asks first), Wi-Fi,
  colour order tucked under "Advanced"). The town saves on Done like everything else (no Save button), the
  team picker has Cancel and marks teams already added, and messages show above the tabs. Default teams in
  `main.py` DEFAULT and the demo: Michigan St (football and basketball), Lions, Tigers, Pistons. The demo
  artifact was republished from this branch. Checked in the demo with Playwright only; `test/run.sh` was not
  run (no MicroPython here). Merge to main only when Andrew says to.
- **Dec 17, about 7:50 pm, same branch: up to 3 weather towns** (Andrew: "More then one weather pick"). The page
  sends `{places: [..up to 3 strings..]}` and reads `S.places` = `[[place, town], ...]` (it falls back to the old
  `place`/`town` if `places` is missing). Towns can be removed or moved up; the first one is the bottom-line
  weather. The demo board takes turns showing each town's weather (sample weather made up per town).
  **Before merging, `board/main.py` needs the same:** a `places` setting, a town lookup and weather download per
  town, one weather turn per town in `build_plan`, and `places` in `state()`. Not done yet.
- **Dec 17, about 7:55 pm, same branch: welcome box.** Andrew: "keep the url and QR code until to site open and
  click a welcome popup. It can be loading everything in the background but don't go off first screen until
  the popup is closed by hitting okay". Phone page: a welcome box shows while `S.welcomed === false` (an older
  board that sends no `welcomed` never shows it); its OK button sends `{welcomed: true}`. Demo: starts with
  `welcomed:false`, keeps drawing the link screen (now with a real QR code, mirroring `tk_screens.link`, using
  qrcode-generator 1.4.4 from cdnjs; plain address text if that cannot load) until OK. QR checked: it decodes
  to `http://192.168.1.50`. **Board side still to do:** a `welcomed` setting (False by default, set back to
  False on Change Wi-Fi), in `state()` and `apply()`, and the main loop showing `scr.link` while it is False
  instead of the 12-second `link_until` after joining Wi-Fi; downloads carry on meanwhile.
- **Dec 17, about 8:00 pm, same branch: Wi-Fi button split in two** (Andrew: "Change WiFi reset everything or
  keep preferences? Maybe an option"). Settings tab: "Move to a new Wi-Fi" (action `forget`, unchanged: clears
  ssid/pw only, keeps everything else; one confirm) and "Erase everything" (new action `reset`, two confirms):
  for handing the ticker to someone else. Demo: `reset` puts the demo settings back as they were at page load.
  **Board side still to do:** `reset` = write DEFAULT (keep `order` and `panel`, which belong to the panels
  fitted, not to the owner), delete the downloaded `teams/` lists if wanted, restart into setup mode; and both
  `forget` and `reset` set `welcomed` back to False.
- **This is the Mini's own repository, `callis11/ticker-mini`, since Dec 15, 2026 (about 8:50 am).** Andrew:
  "Let's branch this off as new idea", then picked "Its own GitHub repo"; he created the empty repository and
  the `mini/` folder of `callis11/bar-ticker` was moved here with its history (`git subtree split`). bar-ticker
  keeps only a pointer, `mini/MOVED.md`. **Mini changes go here, never into bar-ticker.**
- **v1.1 and a demo site (Dec 15, about 11:40 am).** Andrew, about the demo: "Thought add logos and stuff also
  change what stays on top vs bottom". Read the way his bar ticker does it (top row / bottom row). New settings,
  on the phone page under "Top and bottom": `bot` = what the bottom line shows (`scores`, `weather`, `clock`,
  `off`); `bot_all` = keep that line on every screen, not only under games (weather and trivia then use a
  shorter layout; the clock too); `hold` = stay on my team's game while it is live. A game of one of "my teams"
  is never repeated on the bottom line. With weather on the bottom of every screen, Mix stops giving weather a
  turn on top. Defaults keep the look he approved (scores under games only, taking turns).
- **Demo site: `demo/index.html`**, meant for <https://callis11.github.io/ticker-mini/> (the root `index.html`
  forwards there; `.nojekyll` makes GitHub Pages serve the files as they are). **It is one self-contained file
  built by `python3 demo/build.py`** from `demo/demo.src.html` (the screens redrawn in JavaScript with
  Pimoroni's real font tables, a pretend board, sample games that move on by themselves) plus the real
  `board/page.html` (its markup, styles and script are copied in and run unchanged, in a shadow root, talking
  to the pretend board) and the real `board/trivia.txt`. **Run the build again after changing any of those
  three; `test/run.sh` stage 6 fails if `demo/index.html` is out of date.** The JavaScript screens are a second
  copy of `board/tk_screens.py`: change both together. `test/t_demo.js` opens the demo and compares nine scenes
  with the real program's frames dot for dot; all nine match. Logos in the demo are asked for from ESPN in the
  visitor's browser, with the same address the board uses, so the demo is also the first real check of that
  address: from this workspace ESPN cannot be reached, so **whether logos actually appear is unknown until
  Andrew looks.** No logo files are in the repository.
- **The same file is also published as a Claude artifact** ("Ticker Mini demo", republished Dec 15 about 4:00 pm,
  <https://claude.ai/artifact/VXL57tBF39xat6yiy5XY1d>, private to Andrew until he shares it), because on
  Dec 15 at 3:54 pm he could not open the GitHub address (Pages was not on). Artifacts block outside pictures,
  so that copy always shows colour bars instead of logos. Republish it when the demo changes.
- **GitHub Pages has to be switched on for the demo address to work** (Settings > Pages > Deploy from a
  branch > main, folder / (root)). **Not on as of Dec 15, 11:50 am:** this chat cannot switch it on (the GitHub
  connection refuses that setting) and the address did not answer; Andrew was asked to do it. Once it is on,
  open the demo and check that team logos appear; if they do not, the logo address needs another look before
  the first board is loaded.
- **v1.3 (Dec 17, 2026, about 11:30 pm): TV delay, and plays on the whole screen.** Andrew: "Add tv delay and plays
  for on game on whole screen". `cfg["delay"]` 0-120 s (phone page slider "TV delay"): fresh score pages wait in
  `App.pend` and `App.release()` moves them into `boards`/`team_games` once they are that old, so scores, the
  bottom line and alerts all line up with the TV (the bar ticker only delays alerts). At most 10 pages are held
  (memory). The "Stay on my team's game" switch now shows `scr.game`: the live game on the whole screen with
  score, ball, down and distance (red in the red zone) and the last play (`situation.lastPlay.text`, pages every
  3.5 s when long). Plays come only from league score pages, not from a team's own page (so an unranked college
  team's game shows no plays). Tests: `t_delay.py`; screens 27-30; demo check now 11 scenes. Demo site has the
  game view; its delay slider is stored but the sample games ignore it.
- **v1.2 (Dec 17, 2026, late evening): safety for gifting, and moving house.** Andrew asked "Is this safe do we have
  to worry about hacking" and then for the password changes. Setup Wi-Fi now WPA2 with an 8-digit key made once per
  ticker (`cfg["ap_key"]`) and shown only on its screen; the setup page asks for a 4-digit PIN (`cfg["pin"]`);
  every phone-page request except the page itself needs header `X-Pin` (wrong PIN: 1 s delay, 10 misses lock it 5
  minutes); BOOT shows address + PIN; Restart asks first. Andrew: if it moves to a house without its Wi-Fi, it
  should go back to the setup Wi-Fi with a screen saying so: it shows **NO WI-FI FOUND** (red) plus the
  Ticker-Setup name and key, keeps teams/settings, and retries the old Wi-Fi every 5 minutes only when nobody
  has used the setup page for 3 minutes. Tests: `t_setup.py`, `t_pin.py`, `t_move.py` (stages 4-4c). Not yet
  tried on the real board.
- **Real board, Dec 17, 2026: the panel test passed.** Andrew's photo of `board/panel_test.py` running on his two
  Waveshare P2 64x64 panels shows the full outline on both panels, RED/GREEN/BLUE in the right colours (default
  RGB order, generic panel setting), LEFT/RIGHT on the correct panels and the moving dot. The board had been in
  bootloader mode (D: drive); Claude copied Pimoroni's `i75w_rp2350-v0.0.5-micropython-with-filesystem.uf2` onto it.
  The open risk (these panels on this board) is cleared. Not yet tried on the board: the main program and Wi-Fi setup. The board had not
  arrived as of Dec 14 (Micro Center said 5 to 7 business days).
- Layout since Dec 15: `board/` holds exactly the 11 files that go on the board; `test/` is the desk-computer
  test rig; `README.md` is the guide.
- Gifts for friends, not for sale. Andrew's words: "No Music, No games just trivia, weather and sports."
- He liked the screen demo (artifact "Ticker Mini screen demo": "I do like it") and said "Sounds good" to logos
  with an on/off switch, on by default.
- Not answered yet: how many tickers he is making. Offered, not asked for: a cut list for the wood frame.

## Hardware and what was decided (Dec 13-14)
- **Board:** Pimoroni Interstate 75 W (RP2350), PIM727, board only, ordered from Micro Center. Advised against:
  the old Interstate 75 without Wi-Fi (PIM584), a bare Pico 2 W, Plasma 2350 W, Adafruit Matrix Portal M4.
- **Panels:** two Waveshare 64x64 P2 (2 mm pitch) panels, bought, side by side = 128x64, about 10" x 5".
  Desk / shelf version. Flexible panels were advised against.
- **The open risk:** Pimoroni only promises its own panels work. There are forum reports of generic 128x64 panels
  staying blank on this board (DP3364S / FM6373D chips). `board/panel_test.py` finds out in five minutes.
- **Power:** USB-C, 5 V 3 A, brightness held down in software (starts at 60%).
- **Frame:** wood, built by Andrew. Advice given: opening 256 x 128 mm plus 1 mm, at least 1.75" deep, no lip
  over the LEDs, panels fixed from behind with M3 screws, a back that comes off, about 10 degrees of tilt,
  optional diffusion acrylic (Adafruit's 10.2" x 5.1" sheet).
- **USB-C through the wood:** Adafruit "USB C Round Panel Mount Extension Cable" ($9.95; hole 21.5 to 27 mm,
  wood up to 16 mm thick).
- As little soldering as possible: none is needed with these parts.

## Files in `board/` (everything in it is copied to the board's top folder)
| File | Job |
| --- | --- |
| `main.py` | `App`: settings (`config.json`), what shows next (`build_plan`), score alerts, the fetch schedule (`tick`), Wi-Fi / setup mode |
| `tk_json.py` | `Walker`: streaming JSON reader. Fed bytes as they download; keeps only wanted paths. ESPN pages are 300 KB+, the board has ~520 KB RAM total, so pages are never held whole |
| `tk_net.py` | Wi-Fi, setup access point + catch-all DNS, async HTTP(S) GET (chunked + content-length), NTP. One download at a time (`_lock`) |
| `tk_data.py` | ESPN scoreboard / team page / team list, Open-Meteo weather + town lookup, trivia file, colours, time text |
| `tk_more.py` | 2.16's additions, kept out of main.py for memory at start: teams in season, close-game alerts, storage (`fs_free`, `tidy_logos`, `room_for_logo`) |
| `tk_gfx.py` | `Gfx`: PicoGraphics wrapper, whole-frame brightness (viper loop over the frame buffer), PNG logos |
| `tk_screens.py` | One function per screen: sports, strip, weather, trivia, alert, clock, setup, link |
| `tk_web.py` | Phone page server: `/`, `/s`, `/set`, `/teams?lg=`, `/do`; in setup mode `/scan`, `/wifi`, everything else redirects (captive portal) |
| `page.html`, `setup.html` | The phone pages (no outside files) |
| `trivia.txt` | `CATEGORY|question|answer` per line, made from bar-ticker's `trivia.json` (355 lines). Regenerate if trivia.json changes |
| `tk_font.py`, `f14.fnt`, `b12/b11/b10.fnt` | Trivia font (DejaVu Sans Bold, same as the bar ticker), made by `tools/make_font.py` |
| `tk_update.py`, `tk_boot.py`, `boot.py` | Signed updates over Wi-Fi and the roll-back safety net (see Safety in the README) |
| `history.txt` | This day in Detroit sports history (MM-DD|year|text) |
| `tk_logo.py` | Logos: converts ESPN's PNG once into a .lg file with faded edges blended onto black, and draws it |
| `panel_test.py` | Standalone panel check; A = next colour order, BOOT = other panel chip; saves into `config.json` |

Outside `board/`: `demo/index.html` (the demo site, see above), `index.html` (forwards to it), `test/` (the rig).

## Where data comes from
- League scores: `site.api.espn.com/apis/site/v2/sports/<sport>/<league>/scoreboard` (college = ESPN's default
  set, i.e. mostly ranked teams; no `groups=`, those pages are megabytes).
- A chosen team: `.../teams/<id>`. Small (~20 KB), works for unranked college teams. `team.nextEvent[0]` holds the
  current or latest game; there `score` is an object (`displayValue`), the nested team has no colour, and the
  record is `team.record.items[0].summary`. Structure confirmed Dec 14 via a fetch of `nfl/teams/8`.
  When a team's game is also on the league page, the league page wins (`App.my_game`).
- Team lists for the picker: `.../teams?limit=1000`, streamed into `teams/<LG>.txt` on the board, once per league.
- Logos: `a.espncdn.com/combiner/i?img=/i/teamlogos/<dir>/500-dark/<key>.png&h=20&w=20`, then the feed's own
  logo path, then `/500/`. Saved to `logos/` on the board. **Never commit logos.** The combiner address is from
  memory of ESPN's site and is unverified; if it fails the screen falls back to colour bars.
- Weather: Open-Meteo forecast (also gives the UTC offset used for all clock text) and geocoding.
- TLS: certificate check is off (`CERT_NONE`) to save memory; nothing private is sent. After 3 failed score
  fetches the program flips between https and http (`tk_data.TLS`).

## Board facts that shaped the code (from pimoroni/interstate75 and pimoroni-pico source)
- `Interstate75(display=DISPLAY_INTERSTATE75_128X64, panel_type, stb_invert, color_order)`; `i75.display` is
  PicoGraphics PEN_RGB888; `i75.update()`. Frame buffer is 128*64*4 bytes (B, G, R, unused) via `memoryview(display)`.
- **No brightness control is exposed to Python**, so `Gfx.show()` scales the whole frame buffer.
- Fonts: `bitmap8` is used almost everywhere; `bitmap6` only for win-loss records (its R looks like an A).
- `pngdec` skips fully transparent pixels and cannot shrink a picture, hence the server-side resize.
- Panel refresh is interrupt-driven, so the picture holds while Python is busy.

## Testing without the board
`test/run.sh` (needs a MicroPython unix build; instructions at the top of the file). It runs the real program
from `board/` against `test/shim/` (fake PicoGraphics using Pimoroni's real font tables, fake board, small PNG reader) and
`test/fake_server.py` (stand-in ESPN / Open-Meteo built from one real recorded ESPN page). Run again from this repository on Dec 15 after the move: all five stages pass. Dec 14 results:
all five stages pass; ~28 frames a second; about 180 KB in use on the 64-bit desk build (roughly half that on the
board); with a 220 KB desk heap two score fetches ran out of memory, with 150 KB it would not start.

## Unverified until hardware
Panels lighting (Waveshare panel + Interstate 75 is a known gamble), `ap.config(essid=, security=0)`, captive
DNS, asyncio TLS on rp2, real free memory, the `qrcode` module's calls, `switch_pressed(1)` (wrapped in try),
the logo combiner address, ESPN over plain http.

## Ideas not done
Updates over Wi-Fi for gift units (now: plug into a computer and copy files); opponent colour on team-page
games (shown grey); MLB/NBA alert wording; a second pair of panels for 256x64.

## What still links this to bar-ticker
- Nothing at run time. The bar's Pi never pulls this repository, so pushes here cannot restart or change the
  bar ticker.
- `board/trivia.txt` was made from bar-ticker's `trivia.json` (355 questions on Dec 14). New questions added
  there do not arrive here by themselves; convert again when Andrew wants them (one line per question,
  `CATEGORY|question|answer`, plain ASCII).
- A chat that needs both must have both repositories in its session.

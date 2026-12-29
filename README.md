# ScoreBoxTicker (Ticker Mini)

A small sports / weather / trivia ticker to give to a friend. No music, no games.
One Pimoroni **Interstate 75 W (RP2350)** board drives **two 64x64 P2 panels side by side** (128 x 64 dots,
about 10" x 5"). Everything is set from a phone; nothing to type on the ticker itself.

It is a separate program from the bar ticker (`callis11/bar-ticker`), in its own repository since Dec 15, 2026.
Nothing here runs on the bar's Pi.

**Raspberry Pi version (the upgrade, Dec 2026):** see [`pi/`](pi/README.md) and its printed holder in
[`hardware/pi-mount/`](hardware/pi-mount/README.md). The rest of this page is about the Interstate version.

**Try it without a board:** <https://callis11.github.io/ticker-mini/> is a demo that draws the same screens and
has the same phone page (sample scores; needs GitHub Pages switched on for this repository).

## What it shows

- **Sports**: one game at a time: both logos, big bold score, the game clock under it, the time of day in the
  top corner. Before a game: AT, the day, start time, spread, over/under and TV channel down the middle. Other
  scores slide along the bottom in bold, each team in its own colour; weather and trivia wait for them to finish.
  "My teams" always show, and the screen flashes TOUCHDOWN / FIELD GOAL / GOAL / FINAL when they score or finish.
  Team logos are downloaded from ESPN the first time a team appears, shrunk smoothly on the board (like the big
  bar ticker does) and kept there (switch on the phone page).
- **Weather**: now, feels like, high / low, and the next four days, for a ZIP code or town.
- **Trivia**: a question for 9 seconds, then the answer for 4. 355 questions; topics can be switched off.
- **Mix**: goes round all three.
- **Extras**: a message you type on the phone page ("Merry Christmas Mike"), My Teams records and standings,
  a countdown to each team's next game, last week's results, betting line and TV channel before a game, upset
  alerts for ranked college teams, National Weather Service warnings, sunrise/sunset and "snow around 3 PM",
  and "on this day" in Detroit sports history (40 dates, each checked against a source).
- **Buttons**: tap A for the next screen (during trivia: the answer); hold A for the next mode; B shows the
  phone page address.

## What you need for each ticker

| Part | Note |
| --- | --- |
| Pimoroni Interstate 75 W (RP2350), PIM727 | the board |
| Two 64x64 P2 panels | with the ribbon cable and power lead that come with them |
| USB-C power supply, 5 V 3 A, and a cable | a phone charger that says 3 A is fine |
| Panel-mount USB-C socket | for the wood frame |
| A computer with Thonny (free, thonny.org) | only to load the program once |

## 1. Wire it (no soldering)

1. Lay the two panels face down, side by side, arrows on the back pointing the same way.
2. Push the board onto the **input** connector of the first panel (the end the arrows point away from).
3. Short ribbon cable: first panel's **output** to the second panel's **input**.
4. Power lead: the two white plugs go into the panels; the forked ends go under the board's two screws.
   **Red to +, black to -.** Getting this backwards can ruin a panel, so check twice.
5. USB-C into the board.

## 2. Check the board's software (2 minutes)

Plug the board into the computer and open Thonny. Bottom-right corner: pick **MicroPython (Raspberry Pi Pico)**.
In the Shell at the bottom type `import interstate75` and press Enter.

- Nothing happens: good, go on.
- An error: the board needs Pimoroni's software. Get the newest **Interstate 75 W (RP2350)** file from
  <https://github.com/pimoroni/interstate75/releases/latest>, hold **BOOT** and tap **RST** on the board, and drag
  the file onto the "RP2350" drive that appears.

## 3. Copy the program on

On GitHub (<https://github.com/callis11/ticker-mini>): green **Code** button, **Download ZIP**, unzip.
In Thonny: **View > Files**, open the `board` folder, select everything in it, right-click, **Upload to /**.

The `board` folder holds exactly the files the ticker needs and nothing else:

`main.py` `tk_data.py` `tk_gfx.py` `tk_json.py` `tk_net.py` `tk_screens.py` `tk_web.py`
`tk_logo.py` `tk_font.py` `tk_update.py` `tk_boot.py` `boot.py` `h8.fnt` `h10.fnt` `h12.fnt` `h14.fnt` `d18.fnt` `d24.fnt`
`panel_test.py` `page.html` `setup.html` `trivia.txt` `history.txt`

## 4. Panel test (5 minutes)

In Thonny, double-click `panel_test.py` on the board and press the green **Run** button.

You should see a white outline round both panels, the words RED, GREEN and BLUE in their own colours,
LEFT on the left panel, RIGHT on the right, and a dot sliding along the bottom.

| What you see | What to do |
| --- | --- |
| The word RED is not red | Press button **A** on the board. Each press tries the next colour setting. Stop when they match. |
| Nothing lights at all | Press **BOOT** once (switches to the other kind of panel chip). Still nothing: check the power lead and ribbon. |
| LEFT and RIGHT are swapped | Move the board to the other panel and swap the ribbon ends. |
| Speckles, missing rows, or it never lights | Tell Claude exactly what you see. This board is fussy about some panels. |

What works is saved; the real program uses it by itself. Press the red **Stop** button when done.

## 5. First start

Unplug and plug back in. The program starts by itself and the screen says **WI-FI SETUP**.

1. On a phone, join the Wi-Fi called **ScoreBoxTicker-Setup** (no password). If you'd rather lock it, the phone page has
   a switch under Settings; the screen then shows a 4-digit code to type twice (Wi-Fi needs 8 characters).
2. A setup page should pop up. If it does not, open a browser and go to **192.168.4.1**.
3. Pick the home Wi-Fi, type its password, add a ZIP code for weather, and a **4-digit PIN** for the phone
   page if you want one (it can be left empty), press **Save and connect**.
4. Put the phone back on the home Wi-Fi.

The ticker restarts, joins the Wi-Fi and shows a short address (numbers like 192.168.1.50) for 12 seconds.
Open that address on the phone (and enter the PIN, if you picked one). That page is the remote control; add it to
the home screen. If a newer version is out, the ticker installs it first: that adds a few minutes.
Forgot the PIN? Press **BOOT** on the back of the ticker: the screen shows the address and the PIN.

Lost the page, or the ticker was unplugged? Every time it starts it shows its address and QR code for 30
seconds (2 minutes if the router gave it a new address, since an old bookmark won't work then). Scan the code.
Opening the page makes it go away early. The **B** or **BOOT** button shows it again any time.

If it comes back to WI-FI SETUP, the name or password was wrong. Do the steps again.

## 6. The phone page

- Four big buttons: **Mix, Sports, Weather, Trivia**.
- **Brightness**. Starts at 40%, which is plenty indoors and easy on the USB power.
- **Colour**: Cool, Natural or Warm. LED panels lean blue (white looks icy, gold looks green); Natural, the
  default, turns green and blue down a little so colours look right. Pick whichever looks best in the room.
- **My teams**: up to six. Pick the league, then the team. The first time you open a league the ticker fetches
  its team list from ESPN (a few seconds; the two college lists can take a minute or two).
- **Flash when my team scores** and **Show team logos** switches.
- **Other scores to show**: which leagues slide along the bottom and fill in between your teams.
- **Top and bottom**: what the line along the bottom shows (other scores, weather, the clock, or nothing),
  whether that line stays on every screen or only under games, and whether your team's game takes the whole
  screen while they play. That view shows the score, who has the ball, down and distance (red in the red
  zone) and each play as it happens. A game that is on top is never repeated on the bottom.
- **TV delay**: hold scores and score alerts back 0 to 120 seconds so the ticker never beats the TV. Streaming
  apps often run 30 to 60 seconds behind; cable a few seconds.
- **Weather for**: ZIP code or "Town, State".
- **Trivia topics**: tap one to switch it off. (LIONS, PISTONS, MSU, TIGERS, RED WINGS and MICHIGAN are in there;
  a friend who follows other teams may want those off.)
- **Sleep at night**: screen goes dark between two times.
- **More**: test alert, show the address on the ticker, colour fix, restart, change Wi-Fi.

Buttons on the board itself: **A** steps through the four modes, **BOOT** shows the phone address for 15 seconds.

## Moving it to another house

Plug it in at the new place. It tries the Wi-Fi it knows for about a minute, then the screen says
**NO WI-FI FOUND** with the ScoreBoxTicker-Setup Wi-Fi and its password. Do step 5 again with the new Wi-Fi.
Teams and other settings are kept. Every 5 minutes it tries the old Wi-Fi again (in case that router was just
slow to start), but never while someone is using the setup page.

## Safety

- The setup Wi-Fi is open (no password) and only exists during setup; it can be locked with a code on the
  phone page.
- The phone page needs the PIN, if one was picked at setup. After 10 wrong tries it locks for 5 minutes. "Change Wi-Fi" and "Restart" ask
  first.
- Nothing can reach it from the internet; it only fetches scores, weather and updates.
- Scores, logos and weather are fetched over a plain connection (ESPN and the weather service allow it). A
  secure connection needs a big piece of the board's small memory and kept failing after the ticker had run a
  while, which is why logos and records went missing. Nothing private travels that way (no password, no PIN):
  the worst someone on the same Wi-Fi could do is see which teams are followed. Updates still come over a secure
  connection and must carry the owner's signature.
- **Updates over Wi-Fi** install only if they are signed with the owner's private key
  (`ticker-release-key.pem`, kept on Andrew's computer, never on GitHub). The ticker holds just the public
  half, which can check a signature but not make one, and checks every file's size and SHA-256 fingerprint
  against the signed list. A forged list, a changed file or a tampered download is refused (tested). If a new
  version fails to start 3 times, the old one comes back by itself and that version is never tried again.
  To release: commit and push `board/`, run `python3 tools/release.py PATH/TO/ticker-release-key.pem`, commit
  and push `release/`. Tickers check between 3 and 5 AM, or from "Check for an update now". Either way the
  ticker restarts first and checks straight after joining Wi-Fi, when nearly all its memory is free (GitHub
  only answers on a secure connection); the screen says CHECKING FOR AN UPDATE, then UP TO DATE or UPDATING.
  **Back up the key file.** Without it no update can ever reach the tickers again (they would need Thonny).
- The home Wi-Fi password is stored on the board itself, so anyone who takes the ticker and plugs it into a
  computer could read it (as with most smart gadgets). A guest Wi-Fi network avoids that.

## Giving one as a gift

Do steps 1 to 4 yourself. Leave step 5 for your friend: all they need is a phone and their Wi-Fi password.
Worth writing on a card: *"Plug it in. On your phone, join the Wi-Fi called ScoreBoxTicker-Setup with the password on the
screen, and follow the page."*

## It looks after itself

Nobody should have to unplug a gift to fix it. If the board's small memory is nearly full for three minutes, or
downloads keep failing for want of memory, or nothing has downloaded for 45 minutes, the ticker restarts itself:
about 30 seconds, same Wi-Fi, every setting kept. It cannot do this over and over (not in its first 10 minutes,
and normally not within 2 hours of the last time). **Settings > Status** on the phone page says how many times
it has done it and why; a healthy ticker says none. With "Update itself overnight" on it also restarts once
between 3 and 5 AM to check for a new version, which clears its memory every day.

## If something is off

| Trouble | Try |
| --- | --- |
| Stuck on JOINING WI-FI, then WI-FI SETUP | Wrong password, or the router is 5 GHz only. The board needs 2.4 GHz. |
| "GETTING SCORES" never goes away | The Wi-Fi has no internet, or a guest network is blocking it. |
| Phone page will not open | Phone must be on the same Wi-Fi. Press BOOT on the board to see the address again. |
| No logos, just colour bars | Give it a few minutes after a team first shows. If they never come, tell Claude. |
| Screen dims or flickers on bright screens | Turn brightness down, or use a stronger (3 A) power supply. |
| Want to start over | Phone page > More > Change Wi-Fi. Or delete `config.json` in Thonny. |

## What has been tested, and what has not

**Tested** (on a desk computer, running the real program on real MicroPython with a stand-in for the board and
for ESPN; see `test/`): reading a real recorded ESPN score page in every piece size; a full-size 400,000-character
score page arriving in ragged chunks; every screen (pictures in `test/out/` after a run); score alerts
(touchdown, field goal, final); weather and town lookup; trivia; the phone page's every setting, including bad
input; first-time Wi-Fi setup; the panel test file; running in a small amount of memory; the top-and-bottom choices;
and the demo site, which is compared dot for dot with what the real program draws.

**Not tested yet, because the board had not arrived:** that these Waveshare panels light up on this board (the
known risk with the Interstate 75; step 4 finds out in five minutes); joining real Wi-Fi and the setup pop-up;
the secure connection to ESPN from the board itself; ESPN's logo-resizing address; memory on the real board;
the on-screen QR code. Expect the first power-up to need a fix or two. Tell Claude what the screen and Thonny's
Shell say.

Team logos are ESPN's pictures, downloaded onto the board. Fine on a gift at home; not for anything sold.

## Letters and logos

- The bold letters and big score digits are the X Window System's hand-drawn Helvetica Bold dot fonts
  (`tools/fonts/`, Adobe's notice in `tools/fonts/COPYRIGHT`), baked by `tools/make_font.py` into `board/*.fnt`
  at one bit per dot: every dot is fully on or off, which is what looks crisp on LEDs.
- Logos are ESPN's 32-dot pictures, redrawn once for the panel (`board/tk_logo.py`): clean edges instead of a
  dim halo, near-black left dark, colours a third stronger. They stay on the board and are never put in this
  repository.

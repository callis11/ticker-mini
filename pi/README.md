# ScoreBoxTicker, Raspberry Pi version

The upgrade for the gift tickers: a Raspberry Pi 3B+ and an Adafruit RGB Matrix Bonnet in place of the Interstate 75 W.
Same two panels, same phone page and settings, the big bar ticker's logos and letters, and room for every game.

![Every screen, with stand-in logos and scores](screens.png)

**Installed and checked on one real Pi 3B+ (Dec 21): the program, the phone page and live ESPN all work there.** Not yet run with the bonnet
or a panel plugged in (the bonnets arrive Dec 22). Everything else here was tested on a computer with stand-in scores.

## Parts for each ticker

| Part | Note |
| --- | --- |
| Raspberry Pi 3B+ | |
| Adafruit RGB Matrix Bonnet, #3211 | pushes onto the Pi's 40 pins |
| The two 64x64 P2 panels already in the ticker | with their ribbon cables and power lead |
| 5 V 4 A barrel plug supply | goes into the **bonnet** and runs everything (see *Power* under Good to know) |
| microSD card, 8 GB or bigger | |
| Printed Pi holder | `hardware/pi-mount/` |

## 1. Solder the bonnet (5 minutes)

1. **Needed: the E jumper.** On the bottom of the bonnet there is a small pad marked **E** between **8** and **16**. Put a blob of
   solder across the middle pad and the **8** pad. Without it the picture is scrambled or doubled. (If the picture is still
   scrambled with 8, move the blob to 16: a few panels want that.)
2. **Worth doing: the smooth-picture wire.** A short wire on the bonnet from the hole marked **4** to the hole marked **18**. It stops a
   faint shimmer. Nothing to set either way: every time it starts, the ticker checks for the wire and uses the smooth signal when it
   is there (phone page, Settings, Advanced shows which it found).

## 2. Make the card (10 minutes, on the laptop)

1. In **Raspberry Pi Imager** pick **Raspberry Pi 3**, then **Raspberry Pi OS (other) > Raspberry Pi OS Lite (64-bit)**
   (Trixie, or the Legacy one, Bookworm), then the card.
2. Choose **Edit settings** and fill in: hostname `scoreboxticker` (not `ticker`, that is the bar's), a user name and password
   you will remember, **your own Wi-Fi**, Wi-Fi country US, and under Services **Enable SSH**.
3. Write the card and put it in the Pi.

## 3. Plug it together (power off)

1. Bonnet onto the Pi, all 40 pins.
2. Ribbon cable: bonnet to the **input** of the first panel. That is the **left** panel seen from the front, the **right** one seen from the
   back. Second ribbon: its **output** to the second panel's input.
3. The panels' power lead goes to the bonnet's screw terminal. **Red to +, black to -.** Check twice.
4. Barrel plug into the bonnet. The Pi starts by itself.

## 4. Install (about 20 minutes, one line)

On the laptop open PowerShell and type (with your user name): `ssh yourname@scoreboxticker.local`, then paste:

```
curl -sSL https://raw.githubusercontent.com/callis11/ticker-mini/main/pi/install.sh | sudo bash
```

It restarts by itself at the end. About a minute later the panels show a QR code: scan it for the phone page.

To look at the panels first: `sudo sbt test` shows LEFT / RIGHT, RED / GREEN / BLUE and whole panels in each colour.

## Without the bonnet (a test before it arrives)

Sixteen female-to-female jumper wires from the Pi's pins to the **input** socket of the first panel. Everything off while wiring. Go by the letters
printed beside the panel's socket. Pin numbers count along the Pi's 40-pin header (1 is the corner nearest the SD card, odd numbers on that inner row).

| Panel | Pi pin | Panel | Pi pin |
| --- | --- | --- | --- |
| R1 | 23 | G1 | 13 |
| B1 | 26 | GND | 9 |
| R2 | 24 | G2 | 21 |
| B2 | 19 | E | 10 |
| A | 15 | B | 16 |
| C | 18 | D | 22 |
| CLK | 11 | LAT (or STB) | 7 |
| OE | 12 | GND | 14 |

- The **panels** get 5 V from their own supply through the white plugs, never from the Pi's pins. The **Pi** gets its normal USB supply.
- Keep the wires short (20 cm or less). Sparkles or shifted lines are normal on loose wires: Settings, Advanced, slower signal.
- Install with `--wires`: `curl -sSL https://raw.githubusercontent.com/callis11/ticker-mini/main/pi/install.sh | sudo bash -s -- --wires --no-lock`
- When the bonnet arrives: Settings, Advanced, "Bonnet: works it out by itself", then unplug, swap, plug in, and `sudo sbt lock`.
- A Triple Bonnet works with the same option (panels on its first output).

## 5. Bring over a friend's settings (any one of these)

- **Old ticker still working:** plug both in on the same Wi-Fi. New ticker's phone page, Settings, "Replacing an older ticker?": type the
  old one's address and PIN, tap Copy.
- **From the laptop:** save the old board's `config.json` (Thonny) onto the new card's `bootfs` drive as `scoreboxticker-config.json`. It is
  read and removed at the next start. This way brings the Wi-Fi along too.
- Or just set it up fresh on the phone page.

## Changing the Wi-Fi (new router, new password, another house)

Phone page, **Settings**, at the top: it says which Wi-Fi it is on. Tap **Move to a new Wi-Fi**. The ticker shows **WI-FI SETUP** with a code:
scan it with the phone, pick the new Wi-Fi from the list, type its password (and a PIN, if they want one), tap Save. Teams, towns and settings stay.

If the old Wi-Fi is simply gone (moved house, router replaced), it does the same by itself: after a power cut it keeps trying its Wi-Fi
for about a minute and a half, then shows **NO WI-FI FOUND HERE** and the same setup code. While nobody is using the setup page it tries the old
Wi-Fi again every 5 minutes, so a router that was only slow to start is picked up again on its own.

## 6. Before it goes to a friend

Phone page, Settings, **Move to a new Wi-Fi** (keeps the teams) or **Erase everything**. It forgets your Wi-Fi and shows
**WI-FI SETUP** with a code to scan. At their house: scan, pick their Wi-Fi, type the password (a PIN is optional). Done.

## Stocks and news (from version 3.3)

Both are on from the start and take a turn in **Mix**, and each has its own button on the Home tab (**News**, **Stocks**).
Change them on the phone page, **Screen** tab:

- **Stocks:** starts with the S&P 500, the Dow and the Nasdaq. Tap a green button to add or drop one, or type any symbol (AAPL, F, BTC-USD), up to 12.
  A symbol it cannot find says so right there. Prices come from Yahoo Finance's free feed (the one the bar ticker uses) and run about
  15 minutes behind. After the bell the screen says MARKET CLOSED.
- **News:** pick Top stories, Sports, Business or Technology (any mix). Headlines come from Google News, with NPR and the BBC as stand-bys
  (sports: ESPN first), and each one shows whose headline it is. New ones every 20 minutes.
- Either can also run along the **bottom line** (same tab).
- **These two have not run on a real Pi yet.** After updating, run the check once (from PowerShell, with your Pi's name). It has a line for stock
  prices and one for each news feed:

```
ssh -t pi@scoreboxpi.local "curl -sSL https://raw.githubusercontent.com/callis11/ticker-mini/main/pi/check.py | sudo python3 -"
```

## Good to know

- **It is safe to just unplug it.** The card is read-only except for one small file that is made to survive that.
- It restarts itself if it ever gets stuck, and goes back to its setup network if its Wi-Fi is gone.
- **Forgot the PIN or address?** Unplug it and plug it back in; both show for the first 30 seconds.
- **Brightness:** it holds back very bright pictures to stay within 4 A. If a panel flickers on bright screens: Settings, Power plug, 3 A.
- **Power, worth checking on the first one:** the bonnet's barrel plug feeds the Pi through a small 1 A diode, and Adafruit's guide says it is best to
  power the Pi separately. A 3B+ usually runs that way but can run a little low. After ten minutes at your normal brightness look at the phone page,
  Settings, **Status**. If it says the power is low or has dipped, also feed the Pi's own micro-USB socket from the same 4 A supply (a barrel Y-splitter
  and a barrel-to-micro-USB lead).
- **Over SSH:** `sudo sbt log` (what it is doing), `sudo sbt test`, `sudo sbt unlock` (then `install.sh` can be run again), `sudo sbt lock`.

## Sending an update to every Pi ticker

1. Raise `VERSION` in `pi/ticker_pi.py`, run `python3 pi/test/run_tests.py`, commit and push.
2. On the laptop with the key: `python3 pi/release.py PATH\TO\ticker-release-key.pem`, then commit and push `pi/release/`.

The tickers check between 3 and 5 AM. A version that will not start is undone by itself. The Interstate tickers never see these.

## Trying it on a computer

**Windows:** download the repository (green **Code** button, **Download ZIP**), unzip it, open `pi` and double-click `demo-windows.bat`. Real scores, no Pi needed.

Anything else:

```
pip install pillow RGBMatrixEmulator
SBT_DATA=./sbt-data python3 pi/ticker_pi.py --emulator --port 8080
```
The panels show at http://localhost:8888 and the phone page at http://localhost:8080.

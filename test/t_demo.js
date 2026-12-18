// Checks that the demo page (demo/index.html) draws exactly what the real program draws.
// It opens the demo in a browser, has it draw the same scenes t_screens.py drew on the fake panel,
// and compares every dot.  Run after t_screens.py (run.sh does this).  Needs node with playwright.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), http = require('http');
const ROOT = path.dirname(__dirname), OUT = path.join(__dirname, 'out', 'screens');
const server = http.createServer((req, res) => {
  const f = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!f.startsWith(ROOT) || !fs.existsSync(f)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': f.endsWith('.html') ? 'text/html' : 'text/plain' }); res.end(fs.readFileSync(f));
});
(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 }, timezoneId: 'America/New_York' });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error' && !/espncdn|ERR_|Failed to load resource/.test(m.text())) errors.push(m.text()); });
  await page.route('**/a.espncdn.com/**', r => r.abort());          // logos are not part of this check
  await page.goto(base + '/demo/');
  await page.waitForFunction(() => window.MiniDemo && window.MiniDemo.demo.trivia);
  await page.evaluate(() => { MiniDemo.demo.paused = true; });
  const scenes = {
    '7_trivia_longest_q': [0, 64, () => { const D = MiniDemo; let best = null; D.demo.trivia.forEach(q => { const n = D.S.qfit(q[1], 53)[1].length; if (!best || n > best.n || (n === best.n && q[1].length > best.q[1].length)) best = { n, q }; }); D.S.trivia(D.app, best.q, 3000, 9000, false, false); }],
    '11_alert': [0, 64, () => { const D = MiniDemo; D.S.alert(D.app, ['TOUCHDOWN', 'LIONS', 'DET 21  GB 14', D.teamRgb('0076b6', 'bbbbbb')], 0); }],
    '12_alert_final': [0, 64, () => { const D = MiniDemo; D.S.alert(D.app, ['FINAL', 'SPARTANS WIN', 'MSU 78  MICH 71', D.teamRgb('18453b', 'ffffff')], 2000); }],
    '3_sports_final': [9, 53, () => { const D = MiniDemo; D.app.cfg.logos = false; D.S.sports(D.app, D.game('NFL', 'x', 'post', D.side('DET', 'DET', '', 31, '0076b6', 'bbbbbb', '10-3'), D.side('TEN', 'TEN', '', 24, '4b92db', 'bbbbbb', '9-4'), { detail: 'Final' }), false); }],
    '31_pregame_line_channel': [9, 64, () => { const D = MiniDemo; D.app.cfg.logos = false; D.S.sports(D.app, D.game('NFL', 'x', 'pre', D.side('DET', 'DET', '', 0, '0076b6', 'bbbbbb', '11-3'), D.side('CHI', 'CHI', '', 0, '0b162a', 'bbbbbb', '4-10'), { when: (Math.floor(D.app.now / 86400e3) + 4) * 86400e3 + 18 * 3600e3, odds: 'DET -3.5', ou: '47.5', tv: 'FOX' }), true); }],
    '32_last_week_final': [9, 64, () => { const D = MiniDemo; D.app.cfg.logos = false; D.S.sports(D.app, D.game('NFL', 'x', 'post', D.side('DET', 'DET', '', 34, '0076b6', 'bbbbbb', '10-3'), D.side('CHI', 'CHI', '', 17, '0b162a', 'bbbbbb', '9-4'), { detail: 'Final', when: D.app.now - 4 * 86400e3 }), true); }],
    '33_trivia_big': [0, 64, () => { const D = MiniDemo; D.S.trivia(D.app, D.demo.trivia.find(q => D.S.qfit(q[1], 53)[0] === 'h14'), 3000, 9000, false, false); }],
    '34_trivia_b12': [0, 64, () => { const D = MiniDemo; D.S.trivia(D.app, D.demo.trivia.find(q => D.S.qfit(q[1], 53)[0] === 'h12'), 3000, 9000, false, false); }],
    '5_weather_snow': [9, 64, () => { const D = MiniDemo; D.app.cfg.town = 'Somerset'; D.app.wx = { temp: 28, feels: 19, code: 73, days: [['MON', 73, 31, 22], ['TUE', 3, 35, 25], ['WED', 61, 41, 33], ['THU', 0, 38, 20], ['FRI', 95, 44, 30]] }; D.S.weather(D.app, false); }],
    '6_weather_hot': [9, 64, () => { const D = MiniDemo; D.app.wx = { temp: 101, feels: 108, code: 2, days: [['SAT', 2, 103, 78], ['SUN', 0, 99, 75], ['MON', 80, 88, 70], ['TUE', 95, 84, 66], ['WED', 3, 80, 61]] }; D.S.weather(D.app, false); }],
    '19_weather_with_scores_below': [9, 53, () => { const D = MiniDemo; D.app.wx = { temp: 28, feels: 19, code: 73, days: [['MON', 73, 31, 22], ['TUE', 3, 35, 25], ['WED', 61, 41, 33], ['THU', 0, 38, 20], ['FRI', 95, 44, 30]] }; D.S.weather(D.app, true); }],
    '20_trivia_with_scores_below': [0, 53, () => { const D = MiniDemo; const q = D.demo.trivia.find(q => D.S.qfit(q[1], 42)[0] === 'h10'); D.S.trivia(D.app, q, 3000, 9000, false, true); }],
    '21_answer_with_scores_below': [0, 53, () => { const D = MiniDemo; const q = D.demo.trivia.find(q => D.S.qfit(q[1], 42)[0] === 'h10'); D.S.trivia(D.app, q, 0, 9000, true, true); }],
    '28_game_red_zone': [0, 64, () => { const D = MiniDemo; D.S.game(D.app, D.game('NFL', 'x', 'in', D.side('DET', 'DET', '', 17, '0076b6', 'bbbbbb'), D.side('GB', 'GB', '', 14, '204e32', 'bbbbbb'), { detail: '2:05 - 4th', down: '1st & Goal', spot: 'GB 3', rz: true, poss: 'DET', play: 'J.Goff pass short right to A.St. Brown to GB 3 for 21 yards (X.McKinney). Detroit challenged the pass completion ruling, and the play was Upheld.' }), 0); }],
    '30_game_basketball': [0, 64, () => { const D = MiniDemo; D.S.game(D.app, D.game('NBA', 'y', 'in', D.side('DET', 'DET', '', 98, 'c8102e', 'bbbbbb'), D.side('BOS', 'BOS', '', 95, '007a33', 'bbbbbb'), { detail: '4:12 - 4th', play: 'Cade Cunningham makes 26-foot three point jumper (Jalen Duren assists)' }), 0); }],
  };
  let bad = 0;
  for (const [name, [y0, y1, fn]] of Object.entries(scenes)) {
    const f = path.join(OUT, name + '.raw');
    if (!fs.existsSync(f)) { console.log('SKIP', name, '(run t_screens.py first)'); bad++; continue; }
    const raw = fs.readFileSync(f);
    const px = await page.evaluate(fn => { (0, eval)('(' + fn + ')')(); return MiniDemo.pixels(); }, fn.toString());
    let diff = 0;
    for (let y = y0; y < y1; y++) for (let x = 0; x < 128; x++) {
      const o = (y * 128 + x) * 4;                       // program frame: B,G,R at 60% brightness; demo: R,G,B full
      if (raw[o + 2] !== (px[o] * 150) >> 8 || raw[o + 1] !== (px[o + 1] * 150) >> 8 || raw[o] !== (px[o + 2] * 150) >> 8) diff++;
    }
    console.log(diff ? 'DIFFERENT' : 'same     ', name, 'rows', y0 + '-' + (y1 - 1), diff ? '(' + diff + ' dots differ)' : '');
    if (diff) bad++;
  }
  if (errors.length) { console.log('page errors:', errors); bad++; }
  await browser.close(); server.close();
  console.log(bad ? 'demo check FAILED' : 'demo draws the same dots as the real program in all ' + Object.keys(scenes).length + ' scenes');
  process.exit(bad ? 1 : 0);
})();

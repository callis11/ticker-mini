import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import sys, json, time
import interstate75, tk_data, tk_gfx, tk_screens as S
from tk_json import Walker
OUT=RIG + '/out/screens/'
last=[None]
def _of(fb): last[0]=bytes(fb)
interstate75.on_frame=_of
g=tk_gfx.Gfx(); g.tone = 0
def snap(name):
    g.show(); open(OUT+name+'.raw','wb').write(last[0])
class App: pass
app=App(); app.cfg={'logos':True,'town':'Somerset','place':'49282','bot':'scores','bot_all':False,'teams':[],'leagues':['NFL','NBA','NHL','MLB','CFB','CBB']}; app.off=-5*3600; app.segs=[]; app.seg_w=0; app.scroll=0; app.wx=None; app.boards={}
raw=open(RIG + '/fixtures/nfl_sample.json','rb').read()
out=[]; w=Walker(tk_data._B[0],tk_data._B[1],tk_data._B[2],tk_data._Sink('NFL',out)); w.feed(raw)
live=out[0]
def mk(lg,a,asc,h,hsc,state,detail,ac='0076b6',hc='203731',arec='10-3',hrec='9-4',when=0,ar=99,hr=99):
    gm=tk_data.Game(lg); gm.id=a+h; gm.state=state; gm.detail=detail; gm.when=when
    for nm,sc,c,rec,rk,home in ((a,asc,ac,arec,ar,False),(h,hsc,hc,hrec,hr,True)):
        s=tk_data.Side(); s.abbr=nm; s.score=sc; s.color=c; s.alt='bbbbbb'; s.rec=rec; s.rank=rk; s.id=nm; s.home=home
        if home: gm.h=s
        else: gm.a=s
    return gm
now=time.time()
app.boards={'NFL':[live, mk('NFL','DET','31','TEN','24','post','Final'), mk('NFL','GB','0','CHI','0','pre','',when=now+7200)],
            'NBA':[mk('NBA','DET','102','BOS','99','in','4:12 - 4th','c8102e','007a33')]}
S.build_strip(g, app); app.scroll=150
S.sports(g, app, live); S.bottom(g, app); snap('1_sports_live_logos')
app.cfg['logos']=False; S.sports(g, app, live); S.bottom(g, app); snap('2_sports_live_bars')
fin=mk('NFL','DET','31','TEN','24','post','Final','0076b6','4b92db'); app.scroll=420; S.sports(g, app, fin); S.bottom(g, app); snap('3_sports_final')
pre=mk('CBB','MSU','','MICH','','pre','',  '18453b','00274c','8-2','9-1',now+3*86400,7,12); app.segs=[]; S.sports(g, app, pre); S.bottom(g, app); snap('4_sports_pregame_ranked')
odd=mk('NFL','DET','','CHI','','pre','','0076b6','0b162a','11-3','4-10',(now//86400+4)*86400+18*3600); odd.odds='DET -3.5'; odd.ou='47.5'; odd.tv='FOX'
S.sports(g, app, odd, True); snap('31_pregame_line_channel')
old=mk('NFL','DET','34','CHI','17','post','Final','0076b6','0b162a',when=now-4*86400); S.sports(g, app, old, True); snap('32_last_week_final')
# the 40-dot choice: logos a bit smaller, bottom line kept under the games
S.LOGO = 40; app.cfg['logos']=True
bb=mk('NBA','DET','102','BOS','99','in','4:12 - 3rd','c8102e','007a33'); S.sports(g, app, bb); S.bottom(g, app); snap('41_logo40_basketball')
S.sports(g, app, odd); S.bottom(g, app); snap('42_logo40_pregame')
S.LOGO = 0
S.sports(g, app, bb); S.bottom(g, app); snap('43_no_logos_live')
S.sports(g, app, odd); S.bottom(g, app); snap('44_no_logos_pregame')
S.LOGO = 48
app.wx={'temp':28,'feels':19,'code':73,'days':[('MON',73,31,22),('TUE',3,35,25),('WED',61,41,33),('THU',0,38,20),('FRI',95,44,30)],'off':-18000}
S.weather(g, app); snap('5_weather_snow')
app.wx={'temp':101,'feels':108,'code':2,'days':[('SAT',2,103,78),('SUN',0,99,75),('MON',80,88,70),('TUE',95,84,66),('WED',3,80,61)],'off':-18000}
S.weather(g, app); snap('6_weather_hot')
tv=tk_data.Trivia('trivia.txt'); print('trivia', len(tv.offs), 'questions,', len(tv.cats), 'categories:', tv.cats)
longest=None
for i in range(len(tv.offs)):
    f=open('trivia.txt','rb'); f.seek(tv.offs[i]); p=str(f.readline(),'utf-8').strip().split('|'); f.close()
    n=len(S.qfit(g,p[1],53)[1])
    if longest is None or n>longest[0] or (n==longest[0] and len(p[1])>len(longest[1][1])): longest=(n,p)
    if S.qfit(g,p[2],53)[0] is None: print('answer too long', p)
print('most lines:', longest[0], longest[1])
S.trivia(g, app, tuple(longest[1]), 3000, 9000, False); snap('7_trivia_longest_q')
S.trivia(g, app, tuple(longest[1]), 0, 9000, True); snap('8_trivia_answer')
q=tv.pick(('KIDS',)); S.trivia(g, app, q, 6000, 9000, False); snap('9_trivia_random'); S.trivia(g, app, q, 0, 9000, True); snap('10_trivia_random_answer')
S.alert(g, app, ('TOUCHDOWN','LIONS','DET 21  GB 14',tk_data.team_rgb('0076b6','bbbbbb')), 0); snap('11_alert')
S.alert(g, app, ('FINAL','SPARTANS WIN','MSU 78  MICH 71',tk_data.team_rgb('18453b','ffffff')), 2000); snap('12_alert_final')
S.setup(g, 'ScoreBoxTicker-Setup', '192.168.4.1', '58205820'); snap('13_setup')
S.setup(g, 'ScoreBoxTicker-Setup', '192.168.4.1', '58205820', True); snap('25_no_wifi_found')
S.link(g, '192.168.100.157', '4821'); snap('26_link_with_pin')
S.link(g, '192.168.100.157'); snap('14_link_no_qr')
S.clock(g, app, 'GETTING SCORES'); snap('15_clock')
g.level=256; S.sports(g, app, live); S.bottom(g, app); snap('16_full_bright')
# --- top and bottom choices
g.level=150
app.boards['NFL'][1].a.id='8'; app.cfg['teams']=[['NFL','8','DET','Lions','0076b6','bbbbbb']]
S.build_strip(g, app); assert 'DET 31' not in ' '.join(S.strip_text(app)), 'my team must not repeat on the bottom'
assert 'DET 102' in ' '.join(S.strip_text(app)), 'another league team with the same letters stays'
app.cfg['teams']=[]; S.build_strip(g, app); app.scroll=150
app.wx={'temp':28,'feels':19,'code':73,'days':[('MON',73,31,22),('TUE',3,35,25),('WED',61,41,33),('THU',0,38,20),('FRI',95,44,30)],'off':-18000}
S.weather(g, app, True); S.bottom(g, app); snap('19_weather_with_scores_below')
allq=[]
for i in range(len(tv.offs)):
    f=open('trivia.txt','rb'); f.seek(tv.offs[i]); allq.append(tuple(str(f.readline(),'utf-8').strip().split('|'))); f.close()
def first(room, k): return [p for p in allq if S.qfit(g, p[1], room)[0]==k][0]
short=first(42,'h10')
def tally(room, i):
    n={}
    for p in allq:
        k=S.qfit(g,p[i],room)[0]; n[k]=n.get(k,0)+1
    return n
print('question sizes, whole screen:', tally(53,1), '| with the bottom line:', tally(42,1), '| answers:', tally(53,2))
S.trivia(g, app, first(53,'h14'), 3000, 9000, False); snap('33_trivia_big')
S.trivia(g, app, first(53,'h12'), 3000, 9000, False); snap('34_trivia_b12')
assert S.trivia_fits(g, short); print('longest question takes', longest[0], 'lines; fits above the bottom line:', S.trivia_fits(g, tuple(longest[1])))
S.trivia(g, app, short, 3000, 9000, False, True); S.bottom(g, app); snap('20_trivia_with_scores_below')
S.trivia(g, app, short, 0, 9000, True, True); S.bottom(g, app); snap('21_answer_with_scores_below')
app.cfg['bot']='weather'; S.build_strip(g, app); app.scroll=140; print('weather line:', S.strip_text(app))
S.sports(g, app, live); S.bottom(g, app); snap('22_game_with_weather_below')
app.cfg['bot']='clock'; S.build_strip(g, app); S.clock(g, app, '', True); S.bottom(g, app); snap('23_clock_with_clock_below')
app.cfg['bot']='off'; S.build_strip(g, app); assert app.segs==[]
app.cfg['logos']=False; S.sports(g, app, live, True); snap('24_game_no_bottom_line')
# --- one live game on the whole screen, with the last play
g.level=150
S.game(g, app, live, 0); snap('27_game_whole_screen')
print('live game read from ESPN:', live.down, '|', live.spot, '| ball', live.poss, '| play:', live.play)
rz=mk('NFL','DET','17','GB','14','in','2:05 - 4th','0076b6','204e32'); rz.down='1st & Goal'; rz.spot='GB 3'; rz.rz=True; rz.poss='DET'
rz.play='J.Goff pass short right to A.St. Brown to GB 3 for 21 yards (X.McKinney). Detroit challenged the pass completion ruling, and the play was Upheld.'
S.game(g, app, rz, 0); snap('28_game_red_zone')
S.game(g, app, rz, 3600); snap('29_game_long_play_page_2')
nba=mk('NBA','DET','98','BOS','95','in','4:12 - 4th','c8102e','007a33'); nba.play='Cade Cunningham makes 26-foot three point jumper (Jalen Duren assists)'
S.game(g, app, nba, 0); snap('30_game_basketball')
print('done')

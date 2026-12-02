"""Render Discord graphic cards for a night's NBA card.
usage: python3 work/cards.py MMDD OUTDIR
Reads work/run{MMDD}.json, work/cfg_{MMDD}.json, work/bets_{MMDD}.json and work/cards_{MMDD}_meta.json
(tips, tiers, injuries). Writes one PNG per game with a play plus slate.png."""
import json, sys, os, html
from playwright.sync_api import sync_playwright

D, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
run = json.load(open(f'work/run{D}.json'))
cfg = json.load(open(f'work/cfg_{D}.json'))
bets = json.load(open(f'work/bets_{D}.json'))
meta = json.load(open(f'work/cards_{D}_meta.json'))
UNIT = meta.get('unit', 19)

TEAM = {  # abbr, primary, secondary
 'Atlanta Hawks':('ATL','#C8102E','#FDB927'),'Boston Celtics':('BOS','#007A33','#BA9653'),'Brooklyn Nets':('BKN','#2a2a2a','#FFFFFF'),
 'Charlotte Hornets':('CHA','#1D1160','#00788C'),'Chicago Bulls':('CHI','#CE1141','#000000'),'Cleveland Cavaliers':('CLE','#860038','#FDBB30'),
 'Dallas Mavericks':('DAL','#00538C','#B8C4CA'),'Denver Nuggets':('DEN','#0E2240','#FEC524'),'Detroit Pistons':('DET','#C8102E','#1D42BA'),
 'Golden State Warriors':('GSW','#1D428A','#FFC72C'),'Houston Rockets':('HOU','#CE1141','#C4CED4'),'Indiana Pacers':('IND','#002D62','#FDBB30'),
 'LA Clippers':('LAC','#C8102E','#1D428A'),'Los Angeles Lakers':('LAL','#552583','#FDB927'),'Memphis Grizzlies':('MEM','#5D76A9','#12173F'),
 'Miami Heat':('MIA','#98002E','#F9A01B'),'Milwaukee Bucks':('MIL','#00471B','#EEE1C6'),'Minnesota Timberwolves':('MIN','#0C2340','#78BE20'),
 'New Orleans Pelicans':('NOP','#0C2340','#C8102E'),'New York Knicks':('NYK','#006BB6','#F58426'),'Oklahoma City Thunder':('OKC','#007AC1','#EF3B24'),
 'Orlando Magic':('ORL','#0077C0','#C4CED4'),'Philadelphia 76ers':('PHI','#006BB6','#ED174C'),'Phoenix Suns':('PHX','#1D1160','#E56020'),
 'Portland Trail Blazers':('POR','#E03A3E','#000000'),'Sacramento Kings':('SAC','#5A2D81','#63727A'),'San Antonio Spurs':('SAS','#3a3f44','#C4CED4'),
 'Toronto Raptors':('TOR','#CE1141','#A1A1A4'),'Utah Jazz':('UTA','#002B5C','#F9A01B'),'Washington Wizards':('WAS','#002B5C','#E31837')}
TIER = {'CORE':('#22c55e','Core'),'TEST':('#f59e0b','Test'),'CRAFTED':('#38bdf8','CraftedNBA')}

def am(p):
    o = round(-100*p/(1-p)) if p > .5 else (round(100*(1-p)/p) if p < .5 else 100)
    return f'+{o}' if o > 0 else str(o)
def nick(t): return t.split()[-1] if t != 'Portland Trail Blazers' else 'Trail Blazers'
def u(st): return f"{max(.1,round(st/UNIT,1)):.1f}u"
def esc(s): return html.escape(str(s))

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0b0f17;font-family:'Inter',system-ui,sans-serif;color:#e8edf5}
.card{width:1200px;padding:40px 48px 34px;background:radial-gradient(1200px 500px at 0% 0%,#18233a 0%,#0b0f17 60%);position:relative;overflow:hidden}
.top{display:flex;justify-content:space-between;align-items:center;font-size:20px;letter-spacing:.14em;text-transform:uppercase;color:#8a97ad;font-weight:600}
.brand{color:#e8edf5}.brand b{color:#f59e0b}
.match{display:flex;align-items:center;justify-content:space-between;margin:30px 0 26px}
.team{display:flex;align-items:center;gap:20px;width:42%}
.team.h{flex-direction:row-reverse;text-align:right}
.badge{width:96px;height:96px;border-radius:22px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:32px;letter-spacing:.02em;border:3px solid}
.tn{font-size:40px;font-weight:800;line-height:1}.ts{font-size:19px;color:#8a97ad;margin-top:8px;font-weight:500}
.at{font-size:26px;color:#5b6880;font-weight:700}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:24px}
.m{background:#121a29;border:1px solid #1f2a3e;border-radius:14px;padding:14px 18px}
.m .k{font-size:15px;color:#8a97ad;text-transform:uppercase;letter-spacing:.1em;font-weight:600}
.m .v{white-space:nowrap;font-size:24px;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums}
.plays{display:flex;flex-direction:column;gap:12px}
.play{display:flex;align-items:center;background:#131c2c;border:1px solid #233049;border-left:8px solid;border-radius:14px;padding:16px 22px}
.pl{font-size:34px;font-weight:800;flex:1}
.pill{font-size:16px;font-weight:700;padding:6px 12px;border-radius:999px;text-transform:uppercase;letter-spacing:.08em;margin-right:18px}
.px{font-size:28px;font-weight:700;width:130px;text-align:right;font-variant-numeric:tabular-nums}
.un{font-size:28px;font-weight:800;width:120px;text-align:right;color:#f8fafc}
.rc{font-size:17px;color:#8a97ad;width:200px;text-align:right;font-family:ui-monospace,monospace}
.inj{margin-top:22px;font-size:19px;color:#a4b0c4;line-height:1.5}.inj b{color:#f87171;font-weight:700}.inj i{color:#fbbf24;font-style:normal;font-weight:700}
.foot{margin-top:20px;display:flex;justify-content:space-between;font-size:15px;color:#5b6880}
.row{display:grid;grid-template-columns:140px 1fr 190px 100px 90px 120px;align-items:center;padding:13px 18px;border-bottom:1px solid #1c2638;font-size:24px}
.row.h{font-size:15px;color:#8a97ad;text-transform:uppercase;letter-spacing:.1em;font-weight:600;border-bottom:1px solid #2b3850}
.row .g{color:#8a97ad;font-weight:600;font-size:20px}.row .b{font-weight:800}.row .n{text-align:right;font-variant-numeric:tabular-nums}
.tot{display:flex;gap:14px;margin:22px 0 6px}.tot .m{flex:1}
"""

def page(body):
    return f"<!doctype html><html><head><meta charset='utf-8'><link href='https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap' rel='stylesheet'><style>{CSS}</style></head><body>{body}</body></html>"

def badge(t):
    a, p, s = TEAM[t]
    return f"<div class='badge' style='background:{p};border-color:{s};color:{'#111' if s.upper() in ('#FFFFFF',) and p=='#FFFFFF' else '#fff'}'>{a}</div>"

def game_card(g, gb):
    aw, hm = g['aw'], g['hm']; key = f'{aw}|{hm}'
    cr = cfg['crafted'].get(key); m = meta['games'][key]
    sp = g['sp'][0]; fav = aw if sp < 0 else hm; line = f"{TEAM[fav][0]} -{abs(sp):g}"
    margin = g['hp'] - g['ap']; mfav = hm if margin > 0 else aw
    proj = f"{TEAM[aw][0]} {g['ap']:.0f} – {g['hp']:.0f} {TEAM[hm][0]}"
    crt = '–'
    if cr:
        cf = hm if cr['home_margin'] > 0 else aw; crt = f"{TEAM[cf][0]} -{abs(cr['home_margin']):.1f} · {cr['total']:.0f}"
    b2b = lambda t: ' · B2B' if t in cfg['b2b'] else ''
    plays = ''
    for b in gb:
        col, nm_ = TIER[meta['tier'][b['lab'] + '|' + key]]
        plays += (f"<div class='play' style='border-left-color:{col}'><span class='pill' style='background:{col}22;color:{col}'>{nm_}</span>"
                  f"<span class='pl'>{esc(b['lab'])}</span><span class='px'>{am(b['price_pct'])}</span><span class='un'>{u(b['stake'])}</span>"
                  f"<span class='rc'>{esc(b['rules'].split(' (')[0])}</span></div>")
    inj = ' &nbsp;·&nbsp; '.join(m['inj'])
    body = f"""<div class='card'>
<div class='top'><span class='brand'>Maverick<b>Picks</b> · NBA</span><span>{esc(meta['date'])} · {esc(m['tip'])} ET</span></div>
<div class='match'><div class='team'>{badge(aw)}<div><div class='tn'>{nick(aw)}</div><div class='ts'>Away{b2b(aw)}</div></div></div>
<div class='at'>@</div>
<div class='team h'>{badge(hm)}<div><div class='tn'>{nick(hm)}</div><div class='ts'>Home{b2b(hm)}</div></div></div></div>
<div class='grid'>
<div class='m'><div class='k'>Model score</div><div class='v'>{proj}</div></div>
<div class='m'><div class='k'>Model total</div><div class='v'>{g['ap']+g['hp']:.1f}</div></div>
<div class='m'><div class='k'>Market</div><div class='v'>{line} · {g['tot'][0]:g}</div></div>
<div class='m'><div class='k'>CraftedNBA</div><div class='v'>{crt}</div></div></div>
<div class='plays'>{plays}</div>
<div class='inj'>{inj}</div>
<div class='foot'><span>Prices are Novig, as of {esc(meta['asof'])} · 1u = 1 unit</span><span>Bet responsibly · 21+</span></div></div>"""
    return page(body)

def slate():
    rows = ''
    for b in sorted(bets, key=lambda b: (meta['order'].index(f"{b['aw']}|{b['hm']}"), b['market'])):
        key = f"{b['aw']}|{b['hm']}"; col, nm_ = TIER[meta['tier'][b['lab'] + '|' + key]]
        rows += (f"<div class='row'><span class='g'>{TEAM[b['aw']][0]}@{TEAM[b['hm']][0]}</span><span class='b'>{esc(b['lab'])}</span>"
                 f"<span><span class='pill' style='background:{col}22;color:{col};margin:0'>{nm_}</span></span>"
                 f"<span class='n'>{am(b['price_pct'])}</span><span class='n b'>{u(b['stake'])}</span><span class='g n'>{meta['games'][key]['tip']}</span></div>")
    tot = sum(b['stake'] for b in bets)
    nc = sum(1 for b in bets if meta['tier'][b['lab'] + '|' + f"{b['aw']}|{b['hm']}"] == 'CORE')
    body = f"""<div class='card'>
<div class='top'><span class='brand'>Maverick<b>Picks</b> · NBA</span><span>{esc(meta['date'])}</span></div>
<div style='font-size:52px;font-weight:800;margin:24px 0 4px'>Tonight's card</div>
<div style='font-size:21px;color:#8a97ad'>{len(bets)} plays across {len({(b['aw'],b['hm']) for b in bets})} games · {nc} core · prices are Novig, as of {esc(meta['asof'])}</div>
<div class='tot'><div class='m'><div class='k'>Plays</div><div class='v'>{len(bets)}</div></div>
<div class='m'><div class='k'>Total risk</div><div class='v'>{tot/UNIT:.1f}u</div></div>
<div class='m'><div class='k'>Unders</div><div class='v'>{sum(1 for b in bets if b['side']=='Under')}</div></div>
<div class='m'><div class='k'>Sides</div><div class='v'>{sum(1 for b in bets if b['market']=='Spread')}</div></div></div>
<div style='margin-top:18px'><div class='row h'><span>Game</span><span>Play</span><span>Tier</span><span class='n'>Price</span><span class='n'>Size</span><span class='n'>Tip</span></div>{rows}</div>
<div class='inj' style='margin-top:18px'>{esc(meta.get('note',''))}</div>
<div class='foot'><span>Core = validated rules · Test = smaller trial rules · CraftedNBA = their side, our agreement</span><span>Bet responsibly · 21+</span></div></div>"""
    return page(body)

with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1200, 'height': 700}, device_scale_factor=2)
    def shot(h, fn):
        pg.set_content(h, wait_until='networkidle'); pg.locator('.card').screenshot(path=os.path.join(OUT, fn))
    shot(slate(), '00_slate.png')
    for i, k in enumerate(meta['order'], 1):
        g = next(x for x in run if f"{x['aw']}|{x['hm']}" == k)
        gb = [b for b in bets if f"{b['aw']}|{b['hm']}" == k]
        if gb: shot(game_card(g, gb), f"{i:02d}_{TEAM[g['aw']][0]}_{TEAM[g['hm']][0]}.png")
    br.close()
print(sorted(os.listdir(OUT)))

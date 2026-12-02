import sys, json, math
sys.path.insert(0,'work')
from prod import Prod, nm, N
m=Prod('in1201/s3.xlsx'); A=m.A
exec(open('work/outs_1202.py').read())
OK={nm(k):v for k,v in OUTS.items() if v>0}
keys={p['key']:p for p in m.players}
print('outs in PlayerRatings:',sorted(p['name']+'('+p['team'][:3]+f",{p['mpg']:.0f}mpg)" for k,p in keys.items() if k in OK))
print('not on any roster (no 2026-27 minutes):',[k for k in OK if k not in keys])
B2B={'Indiana Pacers','Memphis Grizzlies','Toronto Raptors','Minnesota Timberwolves','LA Clippers','New York Knicks','Phoenix Suns'}   # played 12/1
# Novig 5:49-5:53 PM 12/2 (user screenshots)
G=[('Denver Nuggets','Philadelphia 76ers',(-8.5,.495,.515),(227.5,.52,.485),(.715,.29),None,None),
('Memphis Grizzlies','Detroit Pistons',(3.5,.50,.505),(214.5,.52,.49),(.41,.595),None,None),
('Charlotte Hornets','Boston Celtics',(12.5,.505,.50),(205.5,.485,.525),(.16,.845),(94.5,.58,.455),(108.5,.53,.51)),
('New York Knicks','Milwaukee Bucks',(-8.5,.47,.535),(222.5,.525,.48),(.735,.27),(113.5,.595,.455),(106.5,.56,.49)),
('Los Angeles Lakers','New Orleans Pelicans',(-8.5,.50,.505),(230.5,.50,.505),(.755,.25),(119.5,.52,.49),(110.5,.495,.51)),
('Orlando Magic','Dallas Mavericks',(1.5,.53,.475),(218.5,.49,.515),(.495,.51),(111.5,.425,.61),(109.5,.51,.52)),
('Brooklyn Nets','Oklahoma City Thunder',(11.5,.475,.53),(223.5,.51,.495),(.18,.825),(106.5,.48,.565),(116.5,.56,.47)),
('Toronto Raptors','San Antonio Spurs',(15.5,.525,.48),(214.5,.495,.51),(.13,.875),(102.5,.41,.63),(115.5,.495,.545)),
('Indiana Pacers','Atlanta Hawks',(6.5,.525,.48),(227.5,.505,.50),(.32,.685),(112.5,.455,.59),(117.5,.495,.54)),
('Sacramento Kings','Phoenix Suns',(9.5,.505,.50),(221.5,.515,.495),(.245,.76),None,None),
('Minnesota Timberwolves','LA Clippers',(-4.5,.515,.49),(216.5,.495,.51),(.63,.38),(111.5,.48,.555),(106.5,.505,.535))]
def am(p): return round(-100*p/(1-p)) if p>0.5 else (round(100*(1-p)/p) if p<0.5 else 100)
def imp(o): return -o/(-o+100) if o<0 else 100/(o+100)
def dec(o): return 100/-o if o<0 else o/100
ms,ts=A[14],A[15]; tsd=math.sqrt((ms**2+ts**2)/4)
def wl(mean,sd,cut):
    if abs(cut-round(cut))<1e-6: return 1-N((cut+.5-mean)/sd), N((cut-.5-mean)/sd)
    w=1-N((cut-mean)/sd); return w,1-w
out=[]
for aw,hm,sp,tot,ml,att,htt in G:
    ap,hp,acw,hcw=m.project(aw,hm,OK,aw in B2B,hm in B2B)
    ap0,hp0,_,_=m.project(aw,hm,{},aw in B2B,hm in B2B)
    mg=ap-hp; mkt_m=-sp[0]
    legs=[]
    spec=[('ML',f'{aw} ML',(mg,ms,None),ml[0],ml[1],'away'),('ML',f'{hm} ML',(-mg,ms,None),ml[1],ml[0],'home'),
      ('Spread',f'{aw} {sp[0]:+g}',(mg,ms,-sp[0]),sp[1],sp[2],'away'),('Spread',f'{hm} {-sp[0]:+g}',(-mg,ms,sp[0]),sp[2],sp[1],'home'),
      ('Total',f'Over {tot[0]}',(ap+hp,ts,tot[0]),tot[1],tot[2],None),('Total',f'Under {tot[0]}',(-(ap+hp),ts,-tot[0]),tot[2],tot[1],None),
      ]+([] if att is None else [('TT',f'{aw} TT Over {att[0]}',(ap,tsd,att[0]),att[1],att[2],'away'),('TT',f'{aw} TT Under {att[0]}',(-ap,tsd,-att[0]),att[2],att[1],'away'),
      ('TT',f'{hm} TT Over {htt[0]}',(hp,tsd,htt[0]),htt[1],htt[2],'home'),('TT',f'{hm} TT Under {htt[0]}',(-hp,tsd,-htt[0]),htt[2],htt[1],'home')])
    for mk,lab,(mean,sd,cut),p,pp,side in spec:
        o,oo=am(p),am(pp)
        if mk=='ML': w,l=1-N(-mean/sd),N(-mean/sd)
        else: w,l=wl(mean,sd,cut)
        model=w/(w+l); nv=imp(o)/(imp(o)+imp(oo)); ev=w*dec(o)-l; vig=imp(o)+imp(oo)-1
        card= model-nv>=A[16] and ev>0 and model<=A[17] and vig<=0.11
        kelly=max(0,ev/dec(o)); units=kelly*A[18]*A[19]
        legs.append(dict(mk=mk,lab=lab,price=p,odds=o,model=model,nv=nv,edge=model-nv,ev=ev,units=units,card=card,vig=vig,side=side,fav=o<0))
    disT=abs(ap+hp-tot[0]); disM=abs(mg-mkt_m)
    out.append(dict(aw=aw,hm=hm,ap=ap,hp=hp,ap0=ap0,hp0=hp0,acw=acw,hcw=hcw,sp=sp,tot=tot,ml=ml,att=att,htt=htt,legs=legs,disT=disT,disM=disM,b2b=(aw in B2B,hm in B2B)))
    print(f"\n{aw} @ {hm}: proj {ap:.1f}-{hp:.1f} (no inj {ap0:.1f}-{hp0:.1f}) margin {mg:+.1f} vs mkt {mkt_m:+.1f} (diff {disM:.1f}) | total {ap+hp:.1f} vs {tot[0]} (diff {disT:.1f}) | B2B {aw in B2B}/{hm in B2B}")
    for x in legs:
        flag=('CARD ' if x['card'] else '     ')
        print(f"   {flag}{x['lab']:38s} {x['price']*100:5.1f}c {x['odds']:+5d} model {x['model']*100:5.1f} nv {x['nv']*100:5.1f} edge {x['edge']*100:+5.1f} vig {x['vig']*100:4.1f}")
json.dump(out,open('work/run1202.json','w'),indent=1)

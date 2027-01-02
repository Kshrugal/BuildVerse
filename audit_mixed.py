"""Offline stratified stress test. No player data. Run each game into a separate JSONL file."""
import json, random, re, sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import audit_high_end as old
import combat as sim
import benchmark as bm

# id, cone, set, planar, body, boots, orb, rope, useful stat pool
HSR={
 **{n:(i,w,s,p,'cd','spd' if n in ('Saber','Dr. Ratio') else 'atk%',e,'atk%','atk%')
    for n,(i,w,e,s,p) in old.HSR.items()},
 'The Herta':(1401,23037,122,314,'cd','atk%','Ice','atk%','atk%'),
 'Clara':(1107,23002,105,306,'cr','atk%','Physical','atk%','atk%'),
 'Jing Yuan':(1204,23010,115,318,'cd','atk%','Thunder','atk%','atk%'),
 'Dan Heng IL':(1213,23015,102,309,'cd','atk%','Imaginary','atk%','atk%'),
 'Blade':('1205b1',23009,113,306,'cd','spd','Wind','hp%','hp%'),
 'Castorice':(1407,23040,124,319,'cd','hp%','hp%','hp%','hp%'),
 'Mydei':(1404,23039,122,319,'cd','hp%','Imaginary','hp%','hp%'),
 'Aventurine':(1304,23023,117,306,'cd','spd','def%','def%','def%'),
 'Firefly':('1310b1',23025,119,316,'atk%','spd','atk%','be','break'),
 'Boothill':(1315,23027,119,307,'cr','spd','Physical','be','break'),
 'Rappa':(1317,23033,119,316,'atk%','spd','atk%','be','break'),
}
TYPES=dict(old.TYPES,be='BreakDamageAddedRatioBase',res='StatusResistanceBase',defence='DefenceDelta')
BANDS=(5.5,6,6.5,7)
N=16

def layout(game,scale,mains,i):
    # Draw 3- and 4-line starts, 4 or 5 upgrades, and legal roll tiers.
    # Condition on the number of targeted rolls, never on resulting damage.
    rng=random.Random(f'mixed-v1-{i}')
    band=BANDS[i%len(BANDS)]
    useful=['be','spd','atk%'] if scale=='break' else ['cr','cd',scale]
    other=['hp','atk','defence','hp%','def%','atk%']+(['res'] if game=='hsr' else [])
    if game=='gi':other[2]='def'
    rate=rng.choice([.3,.4,.5,.6,.7])
    pieces=[]
    for main in mains:
        pool=[s for s in useful if s!=main]
        filler=[s for s in other if s!=main and s not in useful]
        rng.shuffle(filler)
        total=rng.choice([8,9])
        count=int(band+rng.random())
        count=min(count,total-(4-len(pool)))
        sub={s:[] for s in pool+filler[:4-len(pool)]}
        def roll(s):
            sub[s].append(rng.randint(8 if game=='hsr' else 7,10))
        for s in sub:roll(s)
        for _ in range(count-len(pool)):
            roll(rng.choices(pool,[rate if s==useful[0] else 1-rate if s==useful[1] else .19 for s in pool])[0])
        for _ in range(total-sum(map(len,sub.values()))):roll(rng.choice(filler[:4-len(pool)]))
        assert main not in sub and len(sub)==4 and sum(map(len,sub.values()))==total
        pieces.append(sub)
    return pieces,sum(sum(v)/10 for p in pieces for k,v in p.items() if k in useful)/len(mains)

def hsr(name,i):
    uid,cone,s,p,*m,scale=HSR[name]
    mains=['hp','atk',*m]
    pieces,x=layout('hsr',scale,mains,i)
    relics=[dict(id=f'6{s if j<=4 else p}{j}',level=15,
            main_affix=dict(type=TYPES.get(main,main+'AddedRatio')),
            sub_affix=[dict(type=TYPES[k],count=len(v),step=sum(v)-8*len(v)) for k,v in sub.items()])
            for j,(main,sub) in enumerate(zip(mains,pieces),1)]
    r=sim.starrail(dict(id=uid,rank=0,light_cone=dict(id=cone,rank=1),relics=relics),'default')
    return dict(game='hsr',name=name,scale=scale,i=i,x=x,score=r.get('score'),reason=r.get('error') or r.get('unranked'))

def emit(row):print(json.dumps(row,allow_nan=False),flush=True)

def run_hsr():
    with ThreadPoolExecutor(3) as pool:
        for r in pool.map(lambda args:hsr(*args),[(n,i) for i in range(N*len(BANDS)) for n in HSR]):
            emit(r)

# First six overlap the original grid. Others are held out from that comparison.
GI={**{n:(k,'atk%') for n,(k,_) in old.GI.items()},
    'xiao':('K9Pr8PjrnJfn','atk%'),'keqing':('9CtB9j7HfLpW','atk%'),
    'lyney':('D77GHppkfQPD','atk%'),'diluc':('8LkdgHHkGhBT','atk%'),
    'neuvillette':('6NKwWcwQ7qq6','hp%'),'hutao':('DTCWdpMFDJC7','hp%'),
    'yelan':('BnRTdRgLcWnn','hp%'),'furina':('FM99b9NrCqhk','hp%'),
    'aratakiitto':('6djRFkqfwnMP','def%'),'albedo':('C7Gdkq79jzgJ','def%'),
    'noelle':('8F9mpb7wDjgW','def%'),'chiori':('MTCMbttGLBbd','def%'),
    'nahida':('6fJKjfTz8cdD','em'),'alhaitham':('6MFd8LRgLWzP','em'),
    'tighnari':('BRqWJbtBCLHf','em'),'sucrose':('7mrqpNzd8fJh','em'),
    'wanderer':('7T6jRWRT7CjF','atk%'),'tartaglia':('8RrKgbwrttJJ','atk%')}
def add_recharge(pieces,mains,scale):
    """Swap one filler line per eligible slot to ER, preserving tiers and target rolls."""
    for main,sub in zip(mains,pieces):
        if main=='er':continue
        source=next(k for k in sub if k not in ('cr','cd',scale))
        sub['er']=sub.pop(source)

def gi(name,recharge=False):
    key,scale=GI[name]
    data=next(t[3] for t in sim.templates[name] if t[1]==key)
    element=dict(Fire='pyro',Water='hydro',Electric='electro',Ice='cryo',Rock='geo',Wind='anemo',Grass='dendro')[sim.roster[name]['element']]
    lines,party=sim.rotation_config(name,data)
    base='\n'.join(re.findall(r'(?im)^\s*'+name+r'\s+(?:char|add\s+weapon)\s*[^;]*;',data))+'\n'
    sets='\n'.join(x for x in lines if re.search(r'\badd\s+set',x))+'\n'
    ceilings=[]
    def run(gear,n,batch=0):
        result=sim.run_gc(base+gear+party.replace('iteration=1000',f'iteration={n}'),name,batch)
        if batch==4:ceilings.append(result['damage'])
        return result
    gear='\n'.join(lines)+'\n'
    s=bm.evaluate(name,lines,element,run,run(gear,1000,1),gear)
    refs=[s[k] for k in ('zero','reference','ceiling')]
    mains=s['mains']
    meta=dict(game='gi',name=name,scale=scale)
    emit(dict(**meta,key=key,mains=mains,zeroMains=s['zeroMains'],weights=s['autoWeights'],old=ceilings[-1],
              new=s['max'],base=s['baseline'],ref=s['benchmark'],reason=sim.rotation_issue(refs)))
    def trial(i):
        pieces,x=layout('gi',scale,mains,i)
        if recharge:add_recharge(pieces,mains,scale)
        rolls=[Counter({k:sum(v)/10 for k,v in p.items()}) for p in pieces]
        a=run(sets+bm.stats_line(name,mains,rolls),1000,1)
        bounds=bm.score_bounds(a,*refs)
        reason=sim.rotation_issue([a,*refs])
        score=None
        if bounds:
            score=bm.scale(a['damage'],*(r['damage'] for r in refs))
            if not 0<=score<=200 or max(score-bounds[0],bounds[1]-score)>10:reason=reason or 'Outside score or uncertainty limits'
        else:reason=reason or 'Unresolved references'
        return dict(**meta,i=i,x=x,score=None if reason else score,reason=reason)
    with ThreadPoolExecutor(2) as pool:
        for row in pool.map(trial,range(16 if recharge else N*len(BANDS))):emit(row)

if __name__=='__main__':
    if sys.argv[1]=='hsr':run_hsr()
    else:
        for name in sys.argv[2:] or GI:
            print(name,file=sys.stderr,flush=True)
            try:gi(name,sys.argv[1]=="recharge")
            except sim.Unsupported as e:emit(dict(game='gi',name=name,reason=str(e)))

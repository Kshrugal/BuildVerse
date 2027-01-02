"""Offline high-end ATK/CRIT parity experiment. Run after installing both engines.
python3 audit_high_end.py > results.jsonl
Never reads profiles, posts data, or changes scoring. Uses pinned simulator presets.
"""
from collections import Counter
import json, math, re, sys
import benchmark as bm
import combat as sim

# Character, light cone, element, set and planar IDs in the bundled engine.
HSR = {
    'Saber': (1014,23045,'Wind',122,306),
    'Seele (enhanced)': ('1102b1',23001,'Quantum',108,309),
    'Archer': (1015,23046,'Quantum',108,309),
    'Acheron': (1308,23024,'Thunder',117,314),
    'Dr. Ratio': (1305,23020,'Imaginary',117,306),
}
GI = {'raidenshogun':('8Gj7PMwRjcrQ','electro'), 'yoimiya':('6CCkK8mc8Tcw','pyro'),
      'arlecchino':('8FjCjcTD6wjB','pyro'), 'yaemiko':('GH6tgfcL6p8c','electro'),
      'ganyu':('6hBBNg7GbQhd','cryo'), 'kamisatoayaka':('Hm9zwRPQWzTF','cryo')}
TYPES = {'hp':'HPDelta','atk':'AttackDelta','cd':'CriticalDamageBase','cr':'CriticalChanceBase',
         'spd':'SpeedDelta','atk%':'AttackAddedRatio','def%':'DefenceAddedRatio','hp%':'HPAddedRatio'}
SPLITS=(.25,.375,.5,.625,.75)
BUDGETS=(4,5,6,7)

def layout(mains,budget,split):
    """Nine 90%-tier rolls, four lines. Reserve one ATK% wherever possible.
    Distribute CRIT Rate globally, respecting the CRIT main-stat exclusion."""
    pieces=[]
    for main in mains:
        stats=[s for s in ('cr','cd','atk%','def%','hp%','def') if s!=main][:4]
        piece=Counter(stats)
        piece['def%']+=9-budget-sum(piece[k] for k in ('def%','hp%','def'))
        pieces.append(piece)
    total=budget*len(mains)-sum(p['atk%'] for p in pieces)
    target=round(total*split)
    for p in pieces:
        if not p['cd']:p['cr']+=9-sum(p.values())
    remaining=target-sum(p['cr'] for p in pieces)
    for p in pieces:
        free=9-sum(p.values())
        extra=min(max(remaining,0),free) if p['cr'] else 0
        if extra:p['cr']+=extra
        if free>extra:p['cd']+=free-extra
        remaining-=extra
    for m,p in zip(mains,pieces):
        assert len(p)==4 and m not in p and sum(p.values())==9 and 1<=min(p.values())<=max(p.values())<=6
        assert sum(p[x] for x in ('cr','cd','atk%'))==budget
    return pieces

def row(game,name,setup,mains,budget,split,p,s,score,bounds=None,reason=None):
    return dict(game=game,name=name,setup=setup,mains=mains,budget=budget,split=split,
                counts=dict(sum(p,Counter())),score=None if reason else score,bounds=bounds,reason=reason,
                anchors=[s[k] for k in ('baseline','benchmark','max')])

def hsr(name,rank):
    uid,cone,element,setid,planar=HSR[name]
    speed=json.loads((sim.root/'hsr-weights.json').read_text())[str(uid)]['SPD']
    mains=['hp','atk','cd','spd' if speed else 'atk%',element,'atk%']
    for budget in BUDGETS:
        for split in SPLITS:
            pieces=layout(mains,budget,split)
            relics=[dict(id=f'6{setid if i<=4 else planar}{i}',level=15,
                         main_affix=dict(type=TYPES.get(main,element+'AddedRatio')),
                         sub_affix=[dict(type=TYPES[k],count=n,step=n) for k,n in piece.items()])
                    for i,(main,piece) in enumerate(zip(mains,pieces),1)]
            s=sim.starrail(dict(id=uid,rank=rank,light_cone=dict(id=cone,rank=1),relics=relics),'default')
            if 'error' in s:raise ValueError(s['error'])
            yield row('hsr',name,'E'+str(rank),mains,budget,split,pieces,s,s.get('score'),reason=s.get('unranked'))

def gi(name):
    key,element=GI[name]
    data=next(t[3] for t in sim.templates[name] if t[1]==key)
    assert sim.constellation(data,name)==0
    lines,party=sim.rotation_config(name,data)
    base='\n'.join(re.findall(r'(?im)^\s*'+name+r'\s+(?:char|add\s+weapon)\s*[^;]*;',data))+'\n'
    sets='\n'.join(x for x in lines if re.search(r'\badd\s+set',x))+'\n'
    def run(gear,n,batch=0):
        return sim.run_gc(base+gear+party.replace('iteration=1000',f'iteration={n}'),name,batch)
    # The production search does not depend on equipped gear. Hold its result fixed.
    gear='\n'.join(lines)+'\n'
    s=bm.evaluate(name,lines,element,run,run(gear,1000,1),gear)
    mains=s['mains']
    refs=[s[k] for k in ('zero','reference','ceiling')]
    for budget in BUDGETS:
        for split in SPLITS:
            pieces=layout(mains,budget,split)
            rolls=[Counter({k:n*.9 for k,n in p.items()}) for p in pieces]
            a=run(sets+bm.stats_line(name,mains,rolls),1000,1)
            bounds=bm.score_bounds(a,*refs)
            reason=sim.rotation_issue([a,*refs])
            score=None
            if bounds:
                score=bm.scale(a['damage'],*(r['damage'] for r in refs))
                if not 0<=score<=200 or max(score-bounds[0],bounds[1]-score)>10:reason=reason or 'Outside score or uncertainty limits'
            else:reason=reason or 'Unresolved references'
            yield row('gi',name,key,mains,budget,split,pieces,s,score,bounds,reason)

def summarize(rows):
    """Fail closed if a run is incomplete or changed its reference between trials."""
    from statistics import median
    cases=[(n,k) for n,(k,_) in GI.items()]+[(n,'E0') for n in HSR]+[('Saber','E6')]
    index={(r['name'],r['setup'],r['budget'],r['split']):r for r in rows}
    expected={(n,k,b,f) for n,k in cases for b in BUDGETS for f in SPLITS}
    if len(index)!=len(rows) or set(index)!=expected:
        raise ValueError('Missing, duplicate or unexpected trials')
    groups={'gi':[], 'hsr':[]}
    print('| Setup | 4 rolls | 5 rolls | 6 rolls | 7 rolls | Estimated rolls at 140% |')
    print('|---|---:|---:|---:|---:|---:|')
    def display(label,values):
        cross=next((b+(140-x)/(y-x) for b,x,y in zip(BUDGETS,values,values[1:]) if x<140<=y),None)
        print('| '+label+' | '+' | '.join(f'{x:.1f}%' for x in values)+' | '+
              (f'{cross:.2f}' if cross is not None else 'Outside range')+' |')
    for n,k in cases:
        first=index[n,k,BUDGETS[0],SPLITS[0]]
        best=[]
        for b in BUDGETS:
            scores=[]
            for f in SPLITS:
                r=index[n,k,b,f]
                if r['reason'] or r['score'] is None or not 0<=r['score']<=200:
                    raise ValueError(f'Unusable trial for {n} {b} {f} — {r["reason"]}')
                a,m,c=r['anchors']
                if not a<m<c or not all(math.isclose(x,y,rel_tol=1e-10) for x,y in zip(r['anchors'],first['anchors'])) or r['mains']!=first['mains']:
                    raise ValueError(f'Inconsistent references for {n}')
                if sum(layout(r['mains'],b,f),Counter())!=r['counts']:
                    raise ValueError(f'Unexpected roll distribution for {n}')
                scores.append(r['score'])
            best.append(max(scores))
        if sorted(best)!=best:raise ValueError(f'Non-monotonic envelope for {n}')
        display(n+' '+('C0' if n in GI else k),best)
        if k!='E6':groups[first['game']].append(best)
    for game,group in groups.items():
        display(game.upper()+' median',[median(v) for v in zip(*group)])

if __name__=='__main__':
    if sys.argv[1:2]==['--summary']:
        summarize([json.loads(line) for line in sys.stdin])
        sys.exit()
    cases=[(n,gi(n)) for n in GI]+[(n,hsr(n,0)) for n in HSR]+[('Saber E6',hsr('Saber',6))]
    for name,rows in cases:
        if len(sys.argv)>1 and name not in sys.argv[1:]:continue
        print(name,file=sys.stderr,flush=True)
        for r in rows:print(json.dumps(r,allow_nan=False),flush=True)

"""Paired HP audit. Hold the three target stats fixed per slot across games."""
import json, re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import audit_mixed as mixed
import benchmark as bm
import combat

GI=('yelan','furina','hutao')
HSR=('Blade','Castorice','Mydei')
# HP%, CR and CD roll counts, then number of 90% rolls in each.
# All remaining target rolls are 80%. Each row is exactly 6 max rolls per slot.
CASES=[(h,r,7-h-r,1,1,2) for h in (1,2) for r in (2,3)]
CASES+=[(1,4,2,1,2,1),(2,1,4,1,1,2)]

def layout(mains,case):
    # Each piece has seven targeted rolls, plus two DEF/DEF% rolls.
    stats=('hp%','cr','cd')
    left=tuple(len(mains)*n for n in case[:3])
    def solve(i,need):
        if i==len(mains):return [] if not any(need) else None
        slots=[range(1,7) if s!=mains[i] else (0,) for s in stats]
        for a in product(*slots):
            if sum(a)!=7:continue
            rem=tuple(x-y for x,y in zip(need,a))
            if min(rem)<0 or max(rem)>6*(len(mains)-i-1):continue
            tail=solve(i+1,rem)
            if tail is not None:return [a,*tail]
    counts=solve(0,left)
    if not counts:raise ValueError((mains,case))
    high=[n*len(mains) for n in case[3:]]
    pieces=[]
    for line in counts:
        p={'def%':[8]}
        if 0 in line:p['def']=[8]
        else:p['def%'].append(8)
        for j,n in enumerate(line):
            if n:
                k=min(n,high[j])
                p[stats[j]]=[9]*k+[8]*(n-k)
                high[j]-=k
        assert len(p)==4 and sum(map(len,p.values()))==9 and max(map(len,p.values()))<=6
        pieces.append(p)
    assert not any(high)
    return pieces

def run_hsr(name,case):
    uid,cone,s,p,*m,_=mixed.HSR[name]
    mains=['hp','atk',*m]
    types=dict(mixed.TYPES,**{'def':'DefenceDelta'})
    relics=[dict(id=f'6{s if j<=4 else p}{j}',level=15,
            main_affix=dict(type=types.get(main,main+'AddedRatio')),
            sub_affix=[dict(type=types[k],count=len(v),step=sum(v)-8*len(v)) for k,v in sub.items()])
            for j,(main,sub) in enumerate(zip(mains,layout(mains,case)),1)]
    result=combat.starrail(dict(id=uid,rank=0,light_cone=dict(id=cone,rank=1),relics=relics),'default')
    return result['score']

def run_gi(name,ref,case):
    pieces=layout(ref['mains'],case)
    rolls=[Counter({k:sum(v)/10 for k,v in p.items()}) for p in pieces]
    text=re.sub(r'(?im)^'+name+r' add stats [^;]*;',bm.stats_line(name,ref['mains'],rolls).strip(),ref['reference']['config'],count=1)
    actual=combat.run_gc(text,name,1)
    refs=[ref[k] for k in ('zero','reference','ceiling')]
    score=bm.scale(actual['damage'],*(v['damage'] for v in refs))
    bounds=bm.score_bounds(actual,*refs)
    assert bounds and max(score-bounds[0],bounds[1]-score)<=10 and 0<=score<=200
    assert not combat.rotation_issue([actual,*refs])
    return score

def reference(name):
    key=mixed.GI[name][0]
    data=next(t[3] for t in combat.templates[name] if t[1]==key)
    lines,party=combat.rotation_config(name,data)
    base='\n'.join(re.findall(r'(?im)^\s*'+name+r'\s+(?:char|add\s+weapon)\s*[^;]*;',data))+'\n'
    def run(gear,n,batch=0):
        return combat.run_gc(base+gear+party.replace('iteration=1000',f'iteration={n}'),name,batch,screen=n in (96,256))
    return bm.search(name,lines,'pyro' if name=='hutao' else 'hydro',run)

if __name__=='__main__':
    for name in HSR+GI:
        if name in GI:ref=reference(name)
        with ThreadPoolExecutor(2) as pool:
            scores=list(pool.map(lambda c:run_hsr(name,c) if name in HSR else run_gi(name,ref,c),CASES))
        print(json.dumps([name,scores]),flush=True)

"""Five-star drop model. Data provenance, assumptions and limits in CALIBRATION.md."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import fsum,isfinite
from bisect import bisect_left

# Aggregate observed substat lines, in the same order as the stat names.
names = {
    'gi': ['HP','ATK','DEF','HP%','ATK%','DEF%','CRIT Rate','CRIT DMG','Energy Recharge','Elemental Mastery'],
    'hsr':['HP','ATK','DEF','HP%','ATK%','DEF%','SPD','CRIT Rate','CRIT DMG','Effect Hit Rate','Effect RES','Break Effect']
}
lines={'gi':[642,665,785,479,486,495,486,494,561,518],
       'hsr':[862,825,851,847,868,853,367,445,441,716,729,682]}
maxima={'gi':[298.75,19.45,23.15,5.83,5.83,7.29,3.89,7.77,6.48,23.31],
        'hsr':[42.33755,21.168775,21.168775,4.32,4.32,5.4,2.6,3.24,6.48,4.32,4.32,6.48]}
main_counts={
 'gi':[{'HP':346},{'ATK':323},
       {'HP%':109,'ATK%':100,'DEF%':96,'Energy Recharge':36,'Elemental Mastery':32},
       {'HP%':60,'ATK%':72,'DEF%':80,'Physical DMG':17,'Element':113,'Elemental Mastery':11},
       {'HP%':75,'ATK%':82,'DEF%':74,'CRIT Rate':41,'CRIT DMG':36,'Healing Bonus':33,'Elemental Mastery':11}],
 'hsr':[{'HP':445},{'ATK':438},
        {'HP%':89,'ATK%':82,'DEF%':80,'CRIT Rate':51,'CRIT DMG':47,'Effect Hit Rate':38,'Outgoing Healing':51},
        {'ATK%':138,'DEF%':142,'HP%':117,'SPD':41},
        {'ATK%':51,'DEF%':55,'HP%':60,'Element':272},
        {'Break Effect':70,'ATK%':121,'DEF%':98,'HP%':122,'Energy Regeneration Rate':26}]
}
four={'gi':373/1746,'hsr':.20}

def main_rate(game,slot,stat):
    counts=main_counts[game][slot]
    if stat=='Outgoing Healing Boost':stat='Outgoing Healing'
    count=counts.get(stat)
    if count is None and stat.endswith(' DMG'):count=counts.get('Element',0)/7
    return (count or 0)/sum(counts.values())

def draws(weights,excluded):
    """Exact successive sampling without replacement, merged by unordered subset."""
    dist={0:1.}
    bits=[(1<<i,w) for i,w in enumerate(weights) if i!=excluded]
    for _ in range(4):
        nxt=Counter()
        for mask,p in dist.items():
            available=[(b,w) for b,w in bits if not mask&b]
            total=sum(w for b,w in available)
            for b,w in available:nxt[mask|b]+=p*w/total
        dist=nxt
        yield dist

def fit(game,iterations=12):
    """Fit line weights to the published marginals, allowing for main exclusions."""
    keys=names[game]
    counts=Counter()
    for slot in main_counts[game]:
        for k,v in slot.items():counts[keys.index(k) if k in keys else -1]+=v
    weights=lines[game]
    for _ in range(iterations):
        expected=[0.]*len(keys)
        for excluded,n in counts.items():
            for size,dist in enumerate(draws(weights,excluded),1):
                if size<3:continue
                factor=n*(four[game] if size==4 else 1-four[game])
                for mask,p in dist.items():
                    for i in range(len(keys)):
                        if mask&(1<<i):expected[i]+=factor*p
        raw=[w*v/e for w,v,e in zip(weights,lines[game],expected)]
        weights=[w/sum(raw) for w in raw]
    return weights

@lru_cache(None)
def fitted(game):return fit(game)

@lru_cache(maxsize=64)
def groups(game,excluded):
    return list(draws(fitted(game),excluded))[-1]

def add(a,b):
    out=Counter()
    for x,p in a.items():
        for y,q in b.items():out[x+y]+=p*q
    return out

@lru_cache(maxsize=512)
def rolls(game,values):
    # Integer lattice, in 1/1200 of a max roll. Each selected line starts once.
    tiers=(840,960,1080,1200) if game=='gi' else (960,1080,1200)
    start={0:1.}
    upgrade=Counter()
    for weight,speed in values:
        part=Counter()
        for t in ((923,1062,1200) if speed else tiers):
            part[round(t*weight)]+=1/len(tiers)
        start=add(start,part)
        for t,p in part.items():upgrade[t]+=p/4
    for _ in range(4):start=add(start,upgrade)
    extra=add(start,upgrade)
    return {k:(1-four[game])*start.get(k,0)+four[game]*extra.get(k,0) for k in set(start)|set(extra)}

def estimate(game,slot,piece,weights,curves=None):
    keys=names[game]
    main=piece[3][0]
    rate=main_rate(game,slot,main)
    if not rate or piece[5]!=5:return None
    w=[weights.get(k+'%',0)*.4 if i<3 else weights.get(k,0) for i,k in enumerate(keys)]
    excluded=keys.index(main) if main in keys else -1
    if not any(v for i,v in enumerate(w) if i!=excluded):return None
    value=0
    for sub in piece[4]:
        if sub[0] not in keys:return None
        i=keys.index(sub[0])
        value+=w[i]*(sub[4] if len(sub)>4 and sub[4] is not None else sub[3]/maxima[game][i])
    mixes=Counter()
    for mask,p in groups(game,excluded).items():
        mixes[tuple(sorted((w[i],k=='SPD') for i,k in enumerate(keys) if mask&(1<<i)))]+=p
    # Compare within 0.01 max rolls to absorb display rounding.
    distribution=Counter()
    for mix,p in mixes.items():
        for x,v in rolls(game,mix).items():distribution[x]+=v*p
    points=sorted(distribution)
    tail=[0.]*(len(points)+1)
    for i in reversed(range(len(points))):tail[i]=tail[i+1]+distribution[points[i]]
    def chance(fraction):
        return tail[bisect_left(points,1200*(value*fraction-.01))]
    if curves is not None:curves.append(lambda f:rate*chance(f))
    prob=chance(1)
    return dict(main=rate,conditional=prob,perSlot=rate*prob,near=rate*chance(.95),points=value)

def collection(probabilities):
    """Expected draws to hit every disjoint slot at least once."""
    return fsum((-1)**(k+1)/sum(s) for k in range(1,len(probabilities)+1)
                for s in combinations(probabilities,k))

def match_budget(curves,target):
    """Bracket a target on a discrete Genshin drop curve. Never extrapolate."""
    def cost(f):
        probs=[curve(f)/5 for curve in curves]
        return collection(probs) if min(probs)>0 else None
    if len(curves)!=5 or not isinstance(target,(int,float)) or not isfinite(target) or target<=0:return
    lo,hi=0.,1.
    if cost(lo)>target:return
    while hi<256 and cost(hi) is not None and cost(hi)<target:lo,hi=hi,hi*2
    for _ in range(36):
        mid=(lo+hi)/2
        value=cost(mid)
        if value is not None and value<target:lo=mid
        else:hi=mid
    a,b=cost(lo),cost(hi)
    if b is None or b<target:return
    return dict(fraction=hi,lower=a,upper=b)

def report(game,c,weights,target=None):
    curves=[]
    size=len(main_counts[game])
    pieces=[estimate(game,i,c['gear'][str(i)],weights,curves) if str(i) in c['gear'] else None for i in range(size)]
    pools=[pieces] if game=='gi' else [pieces[:4],pieces[4:]]
    def expectation(field):
        if all(p and p[field]>0 for p in pieces):
            return sum(collection([p[field]/len(pool) for p in pool]) for pool in pools)
    match=match_budget(curves,target) if game=='gi' and all(p and p['points']>0 for p in pieces) else None
    return dict(pieces=pieces,match=match,expected=expectation('perSlot'),near=expectation('near'),weights=weights)

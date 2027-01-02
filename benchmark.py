"""Legal five-slot reference builds, evaluated by the same gcsim rotation as the import."""
from collections import Counter
from itertools import product
from pathlib import Path
import math,random,re

root=Path(__file__).parent
grade_file=root/'engines/fribbels/src/lib/scoring/dpsScore.ts'
grades=[(float(n),key) for key,n in re.findall(r"'([^']+)': (\d+),",grade_file.read_text().split('const SimScoreGrades = {')[1].split('}')[0])]
def grade(score):
    return next((key for n,key in grades if round(score,5)>=n),'?')

def scale(d,a,b,c):
    if not a<b<c:raise ValueError('Unordered reference damage')
    return 100*(d-a)/(b-a) if d<b else 100+100*(d-b)/(c-b)

high={'hp':298.75,'hp%':.0583,'atk':19.45,'atk%':.0583,'def':23.15,'def%':.0729,'cr':.0389,'cd':.0777,'er':.0648,'em':23.31}
# KQM Calculation Standard 3, five-star average rolls.
average={'hp':253.94,'hp%':.0496,'atk':16.54,'atk%':.0496,'def':19.68,'def%':.062,'cr':.0331,'cd':.0662,'er':.0551,'em':19.82}
mains={'hp':4780,'atk':311,'atk%':.466,'def%':.583,'hp%':.466,'em':186.5,'er':.518,'cr':.311,'cd':.622,'heal':.359,'phys%':.583,**{k+'%':.466 for k in 'cryo pyro hydro electro dendro geo anemo'.split()}}
def main_choices(lines,element):
    total=Counter()
    for k,v,n in re.findall(r'([a-z]+%?)\s*=\s*([.\d]+)(?:\s*\*\s*(\d+))?',lines.lower()):
        if k in mains:total[k]+=float(v)*int(n or 1)
    shared=['atk%','hp%','def%','em']
    gob=shared+[k for k in mains if k.endswith('%') and k not in shared and total[k]>.4]
    def fit(combo):
        allocated=Counter(combo)
        return sum(max(0,n*mains[k]-total[k])/(high.get(k,.05)) for k,n in allocated.items())+sum(max(0,total[k]-allocated[k]*mains[k])/(high.get(k,.01)) for k in total)
    cand=list(product(shared+['er'],gob,shared+['cr','cd','heal']))
    best=min(cand,key=fit)
    if total['hp']<4600 or total['atk']<300:best=('atk%',element+'%','cr')
    return ['hp','atk',*best]

def plan(main,weights,perfect,seed=0):
    rng=random.Random(seed)
    # Two starts of every type for 100%. Four distinct legal starts per piece.
    if not perfect:
        for _ in range(500):
            pieces=[Counter() for k in main]
            order=list(high)*2
            rng.shuffle(order)
            for stat in order:
                opts=[i for i,m in enumerate(main) if m!=stat and len(pieces[i])<4 and not pieces[i][stat]]
                if not opts:break
                i=min(opts,key=lambda j:len(pieces[j])+rng.random())
                pieces[i][stat]+=1
            else:break
        else:raise ValueError('No starting allocation')
    else:
        pieces=[Counter(sorted((k for k in high if k!=m),key=lambda k:-weights[k])[:4]) for m in main]
    counts=sum(pieces,Counter())
    for _ in range(5 if perfect else 4):
        for i in sorted(range(5),key=lambda j:-max(weights[k] for k in pieces[j])):
            def gain(k):
                return weights[k]/(1+counts[k]*(.085 if k in ('cr','cd') else .045))
            # Two fixed starts plus up to two distributed rolls per eligible slot.
            eligible=[k for k in pieces[i] if perfect or counts[k]<2+2*(5-main.count(k))]
            k=max(eligible,key=gain)
            pieces[i][k]+=1
            counts[k]+=1
    return pieces

def stats_line(name,main,pieces,perfect):
    values=Counter()
    for k in main:values[k]+=mains[k]
    for k,n in sum(pieces,Counter()).items():
        values[k]+=n*(high if perfect else average)[k]
    return name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in values.items())+';\n'

weight_labels={'atk%':'ATK%','def%':'DEF%','hp%':'HP%','em':'Elemental Mastery',
                'er':'Energy Recharge','cr':'CRIT Rate','cd':'CRIT DMG'}
def auto_weights(gains):
    """Character stat weights in Fribbels' format, for grading artifacts.

    gains are relative damage increases from the same number of maximum rolls
    of each stat, measured on the 100% reference build. The optimizer has
    balanced that build, so the gains reflect the character rather than
    whatever the imported gear happens to be short of. Like Fribbels' presets,
    CRIT Rate and CRIT DMG share one weight and weights use quarter steps.
    Flat stats are derived from their percentage stat when scoring.
    """
    g={k:max(0,gains.get(k,0)) for k in weight_labels}
    crit=max(g['cr'],g['cd'])
    g['cr']=g['cd']=crit
    peak=max(g.values())
    if peak<=0:return {}
    return {label:round(4*g[k]/peak)/4 for k,label in weight_labels.items()}

def guard(result,reason=None):
    score=result.get('score')
    if score is None:return result
    if score<0:reason=reason or 'Below the main-stat baseline. Check gear levels, sets and main stats.'
    if score>200:reason=reason or 'Above the estimated ceiling. Reference search inconclusive.'
    if reason:
        result.pop('score')
        result.pop('grade',None)
        result['unranked']=reason
    return result

def select_plan(main,weights,perfect,seed=0):
    if perfect:return plan(main,weights,True,seed)
    # A single random placement of the fixed rolls can strand upgrade slots.
    # Compare placements cheaply before paying for combat simulations.
    def merit(pieces):
        counts=sum(pieces,Counter())
        return sum(weights[k]*math.log1p(counts[k]*.05) for k in high)
    return max((plan(main,weights,False,seed*16+i) for i in range(16)),key=merit)

def score_bounds(actual,z,b,c):
    # Four two-sided normal intervals at 98.75% each. Bonferroni gives
    # approximately 95% simultaneous coverage, conditional on the search.
    def span(x):
        radius=2.498*x['sd']/math.sqrt(x['n'])
        return x['damage']-radius,x['damage']+radius
    (lo,hi),a,m,t=map(span,(actual,z,b,c))
    if a[1]>=m[0] or m[1]>=t[0]:return None
    # Check all corners, including extrapolations outside the anchors.
    scores=[scale(d,*refs) for d in (lo,hi) for refs in product(a,m,t)]
    return min(scores),max(scores)

def transfers(main,pieces,perfect):
    """Move one upgrade between existing stats on a single piece."""
    counts=sum(pieces,Counter())
    seen=set()
    for i,piece in enumerate(pieces):
        for src,n in piece.items():
            if n<=1:continue
            for dst in piece:
                if src==dst or (src,dst) in seen:continue
                if not perfect and counts[dst]>=2+2*(5-main.count(dst)):continue
                seen.add((src,dst))
                candidate=[p.copy() for p in pieces]
                candidate[i][src]-=1
                candidate[i][dst]+=1
                yield candidate

def evaluate(name,lines,element,run,actual,equipped):
    sets='\n'.join(x for x in lines if re.search(r'\badd\s+set',x))+'\n'
    main=main_choices('\n'.join(lines),element)
    def gear(m,p=(),perfect=False):
        return sets+stats_line(name,m,p,perfect)
    cache={}
    def trial(text):
        if text not in cache:cache[text]=run(text,96)['damage']
        return cache[text]
    def probe(text,rolls):
        base=trial(text)
        return {k:max(0,trial(text+f'{name} add stats {k}={high[k]*rolls:.7f};\n')/base-1)
                for k in high}
    # The search is independent of the imported equipment. Gear advice instead
    # uses the imported set and stats, so capped CRIT and ER can lose value.
    weights=probe(gear(main,[Counter({k:2 for k in high})]),6)
    gains=probe(equipped,3)
    # Search alternative main stats around the preset. Keep the chosen mains
    # fixed across the three anchors so the only change is the roll budget.
    primary=max(['atk%','hp%','def%','em','er'],key=weights.get)
    variants=[main,main[:2]+[primary]+main[3:],main[:4]+['cr'],main[:4]+['cd'],main[:3]+[element+'%']+main[4:]]
    def best(m,perfect):
        candidates=[]
        for j in range(6):
            w=weights.copy()
            w['cr']*=[1,.4,1.6,1,.8,0][j]
            w['cd']*=[1,1.4,.7,1,1,1.5][j]
            if j==3:w[primary]*=2
            if j==4:w['er']*=2
            p=select_plan(m,w,perfect,j)
            candidates.append(p)
        unique={gear(m,p,perfect):p for p in candidates}
        top=max(unique,key=trial)
        # Refine the winner with legal one-upgrade moves. Keep the original
        # finalist in the independent confirmation round to limit search noise.
        for p in transfers(m,unique[top],perfect):
            unique.setdefault(gear(m,p,perfect),p)
        finalists=sorted(unique,key=trial,reverse=True)[:3]
        if top not in finalists:finalists.append(top)
        text=max(finalists,key=lambda t:run(t,256,6 if perfect else 5)['damage'])
        return text,unique[text]
    secondary=max(['atk%','hp%','def%','em'],key=weights.get)
    for i,choices in [(2,['er',secondary]),(3,[secondary,'em']),(4,[secondary])]:
        variants.extend(main[:i]+[v]+main[i+1:] for v in choices)
    def merit(m):
        return trial(gear(m,select_plan(m,weights,False)))
    main=list(max(dict.fromkeys(map(tuple,variants)),key=merit))
    # A second pass allows multiple simultaneous changes to the preset.
    for i,choices in [(2,[secondary,'er']), (3,[secondary,element+'%']), (4,['cr','cd',secondary])]:
        main=max([main]+[main[:i]+[k]+main[i+1:] for k in choices],key=merit)
    normal,p1=best(main,False)
    perfect,p2=best(main,True)
    # Grade artifacts with weights measured at the balanced 100% build.
    character_weights=auto_weights(probe(normal,4))
    z=run(gear(main),1000,2)
    b=run(normal,1000,3)
    c=run(perfect,1000,4)
    anchors=[x['damage'] for x in [z,b,c]]
    result=dict(autoWeights=character_weights,gains=gains,reference=b,zero=z,ceiling=c,baseline=anchors[0],benchmark=anchors[1],max=anchors[2],
        mains=main,allocations=[p1,p2],ratio=100*actual['damage']/b['damage'])
    bounds=score_bounds(actual,z,b,c)
    if not bounds:
        return dict(result,unranked='Reference damage overlaps or reverses. Choose a different rotation.')
    score=scale(actual['damage'],*anchors)
    result['bounds']=bounds
    margin=max(score-bounds[0],bounds[1]-score)
    if score>200+margin:
        return dict(result,unranked='This build beats the estimated ceiling. The reference search is inconclusive.')
    reason=None
    warnings=sorted({k for x in (actual,z,b,c) for k,v in (x.get('warnings') or {}).items() if v})
    result['warnings']=warnings
    if set(warnings)-{'swap_cd','skill_cd','dash_cd','burst_cd'}:
        reason='Rotation warnings. Review the simulation details or switch presets.'
    elif margin>10:
        reason='Sampling uncertainty exceeds 10 points. Try another rotation.'
    return guard(dict(result,score=score,grade=grade(score),margin=margin),reason)

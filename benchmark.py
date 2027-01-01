"""Legal five-slot reference builds, evaluated by the same gcsim rotation as the import."""
from collections import Counter
from itertools import product
from pathlib import Path
import math,random,re,json

root=Path(__file__).parent
grade_file=root/'engines/fribbels/src/lib/scoring/dpsScore.ts'
grades=[(float(n),key) for key,n in re.findall(r"'([^']+)': (\d+),",grade_file.read_text().split('const SimScoreGrades = {')[1].split('}')[0])]
def grade(score):
    return next((key for n,key in grades if round(score,5)>=n),'?')

def scale(d,a,b,c):
    if not a<b<c:raise ValueError('Unordered reference damage')
    return 100*(d-a)/(b-a) if d<b else 100+100*(d-b)/(c-b)

high={'hp':298.75,'hp%':.0583,'atk':19.45,'atk%':.0583,'def':23.15,'def%':.0729,'cr':.0389,'cd':.0777,'er':.0648,'em':23.31}
eff=json.loads((root/'affixes.json').read_text())
low={k:high[k]*eff[str(501001+10*i)] for k,i in zip(high,[2,3,5,6,8,9,20,22,23,24])}
mains={'hp':4780,'atk':311,'atk%':.466,'def%':.583,'hp%':.466,'em':187,'er':.518,'cr':.311,'cd':.622,'heal':.359,'phys%':.583,**{k+'%':.466 for k in 'cryo pyro hydro electro dendro geo anemo'.split()}}
def main_choices(lines,element):
    total=Counter()
    for k,v in re.findall(r'([a-z]+%?)\s*=\s*([.\d]+)',lines.lower()):
        if k in mains:total[k]+=float(v)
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
                cap=10-2*main.count(k)
                excess=max(0,counts[k]-cap)
                penalty=1 if perfect else (excess+1)**.75-excess**.75
                return weights[k]*penalty/(1+counts[k]*(.085 if k in ('cr','cd') else .045))
            k=max(pieces[i],key=gain)
            pieces[i][k]+=1
            counts[k]+=1
    return pieces

def stats_line(name,main,pieces,perfect):
    values=Counter()
    for k in main:values[k]+=mains[k]
    for k,n in sum(pieces,Counter()).items():
        threshold=10-2*main.count(k)
        if not perfect and n>threshold:n=threshold+(n-threshold)**.75
        values[k]+=n*(high if perfect else low)[k]
    return name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in values.items())+';\n'

def auto_weights(weights):
    labels={'atk%':'ATK%','def%':'DEF%','hp%':'HP%','em':'Elemental Mastery',
            'er':'Energy Recharge','cr':'CRIT Rate','cd':'CRIT DMG'}
    peak=max(weights.get(k,0) for k in labels)
    if peak<=0:return {}
    return {label:round(4*weights.get(k,0)/peak)/4 for k,label in labels.items()}

def guard(result,reason=None):
    score=result.get('score')
    if score is None:return result
    if score<0:reason=reason or 'Below the main-stat baseline. Check artifact levels, sets and main stats.'
    if score>200:reason=reason or 'Above the estimated ceiling. Reference search inconclusive.'
    if reason:
        result.pop('score')
        result.pop('grade',None)
        result['unranked']=reason
    return result

def evaluate(name,lines,element,run,actual):
    sets='\n'.join(x for x in lines if re.search(r'\badd\s+set',x))+'\n'
    main=main_choices('\n'.join(lines),element)
    def gear(m,p=(),perfect=False):
        return sets+stats_line(name,m,p,perfect)
    def trial(text):
        return run(text,96)['damage']
    # Probe relevant stats with the real team, including reactions, crit caps and ER.
    probe=gear(main,[Counter({k:2 for k in high})],True)
    base=trial(probe)
    weights={}
    for k in high:
        if k in ('hp','atk','def'):
            continue
        weights[k]=max(0,trial(probe+f'{name} add stats {k}={high[k]*6:.7f};\n')/base-1)
    for k,r in [('atk',.4),('hp',.35),('def',.4)]:weights[k]=weights[k+'%']*r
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
            p=plan(m,w,perfect,j)
            candidates.append(p)
        unique={gear(m,p,perfect):p for p in candidates}
        text=max(unique,key=trial)
        return text,unique[text]
    main=list(max(dict.fromkeys(map(tuple,variants)),key=lambda m:trial(gear(m,plan(m,weights,False)))))
    normal,p1=best(main,False)
    perfect,p2=best(main,True)
    z=run(gear(main),1000,2)
    b=run(normal,1000,3)
    c=run(perfect,1000,4)
    anchors=[x['damage'] for x in [z,b,c]]
    result=dict(autoWeights=auto_weights(weights),reference=b,zero=z,ceiling=c,baseline=anchors[0],benchmark=anchors[1],max=anchors[2],
        mains=main,allocations=[p1,p2],ratio=100*actual['damage']/b['damage'])
    def var(x):return x['sd']**2/x['n']
    if any(y['damage']-x['damage']<=1.96*math.sqrt(var(x)+var(y)) for x,y in ((z,b),(b,c))):
        return dict(result,unranked='Reference damage overlaps or reverses. Choose a different rotation.')
    score=scale(actual['damage'],*anchors)
    l,h=(z,b) if score<100 else (b,c)
    span=h['damage']-l['damage']
    t=(actual['damage']-l['damage'])/span
    margin=196*math.sqrt(var(actual)+(1-t)**2*var(l)+t*t*var(h))/span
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

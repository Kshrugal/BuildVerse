"""Legal five-slot reference builds, evaluated by the same gcsim rotation as the import."""
from collections import Counter
from itertools import product
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import math,os,re,threading

root=Path(__file__).parent
grade_file=root/'engines/fribbels/src/lib/scoring/dpsScore.ts'
grades=[(float(n),key) for key,n in re.findall(r"'([^']+)': (\d+),",grade_file.read_text().split('const SimScoreGrades = {')[1].split('}')[0])]
def grade(score):
    return next((key for n,key in grades if round(score,5)>=n),'?')

def scale(d,a,b,c):
    if not a<b<c:raise ValueError('Unordered reference damage')
    return 100*(d-a)/(b-a) if d<b else 100+100*(d-b)/(c-b)

high={'hp':298.75,'hp%':.0583,'atk':19.45,'atk%':.0583,'def':23.15,'def%':.0729,'cr':.0389,'cd':.0777,'er':.0648,'em':23.31}
# Fribbels' 100% benchmark (benchmarkScoringParams in simScoringUtils.ts),
# mapped from six relics to five artifacts. Both games allow 9 rolls per piece.
PIECES=5
ROLL_GOAL=8*PIECES   # Fribbels: 48 of 54 rolls, 8 per relic
FREE_ROLLS=2         # rolls locked into every substat
CAP_PER_PIECE=5      # maxPerSub 30 = 5 per relic, less 5 per matching main stat
DR_PER_PIECE=2       # diminishing returns past 12 rolls, less 2 per matching main stat
# Fribbels rolls the benchmark at 80% of a maximum roll. Genshin uses the same
# fraction. (Matching the ratio to an average roll instead, 0.8/0.9*0.85, scored
# Genshin builds higher than Star Rail builds with similar relic grades.)
QUALITY=.8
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

def plan(main,weights):
    """The 200% build: four distinct starting stats per piece and five maximum upgrades."""
    pieces=[Counter(sorted((k for k in high if k!=m),key=lambda k:-weights[k])[:4]) for m in main]
    counts=sum(pieces,Counter())
    for _ in range(5):
        for i in sorted(range(5),key=lambda j:-max(weights[k] for k in pieces[j])):
            def gain(k):
                return weights[k]/(1+counts[k]*(.085 if k in ('cr','cd') else .045))
            k=max(pieces[i],key=gain)
            pieces[i][k]+=1
            counts[k]+=1
    return pieces

def stats_line(name,main,pieces):
    """Main stats plus maximum rolls in a legal artifact layout (the 200% build)."""
    values=Counter()
    for k in main:values[k]+=mains[k]
    for k,n in sum(pieces,Counter()).items():
        values[k]+=n*high[k]
    return name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in values.items())+';\n'

def roll_cap(main,k):
    return max(FREE_ROLLS,CAP_PER_PIECE*(PIECES-main.count(k)))

def effective_rolls(main,k,n):
    """Fribbels' dpsDiminishingReturns for one stat of the 100% benchmark."""
    lower=DR_PER_PIECE*(PIECES-main.count(k))
    if n<=lower:return n
    excess=n-lower
    return lower+excess**.75

def free_rolls():
    return Counter(dict.fromkeys(high,FREE_ROLLS))

def reference_line(name,main,rolls):
    """Main stats plus the 100% benchmark's substat rolls."""
    values=Counter()
    for k in main:values[k]+=mains[k]
    for k,n in rolls.items():
        values[k]+=QUALITY*high[k]*effective_rolls(main,k,n)
    return name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in values.items())+';\n'

def heuristic_rolls(main,weights):
    """Place the rolls that are not locked by linear weights, as a starting point."""
    rolls=free_rolls()
    for _ in range(ROLL_GOAL-sum(rolls.values())):
        def gain(k):
            if rolls[k]>=roll_cap(main,k):return -1
            return weights[k]*(effective_rolls(main,k,rolls[k]+1)-effective_rolls(main,k,rolls[k]))
        rolls[max(high,key=gain)]+=1
    return rolls

def reference_moves(main,rolls,useful):
    """Move one roll between stats without touching the locked rolls."""
    for src,n in rolls.items():
        if n<=FREE_ROLLS:continue
        for dst in useful:
            if dst==src or rolls[dst]>=roll_cap(main,dst):continue
            candidate=rolls.copy()
            candidate[src]-=1
            candidate[dst]+=1
            yield candidate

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

def rotation_issue(runs):
    for run in runs:
        duration=run['duration']
        if duration<=0:return 'No simulation time.'
        if sum(t['waits'].get(k,0) for t in run['timing'] for k in ('insufficient_energy','insufficient_stamina'))>.05*duration:
            return 'Energy or stamina waits exceed 5% of the run. Check the rotation.'
        if (run.get('warnings') or {}).get('target_overlap'):
            return 'Overlapping targets prevent a reliable damage comparison.'
    return None

def sustainable_mains(main,baseline,check):
    """Only try ER sands when the full baseline fails the rotation gate."""
    if main[2]=='er' or not rotation_issue([baseline]):return main,baseline
    candidate=[*main]
    candidate[2]='er'
    trial=check(candidate)
    if rotation_issue([trial]):return main,baseline
    return candidate,trial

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

def transfers(main,pieces):
    """Move one upgrade between existing stats on a single piece."""
    seen=set()
    for i,piece in enumerate(pieces):
        for src,n in piece.items():
            if n<=1:continue
            for dst in piece:
                if src==dst or (src,dst) in seen:continue
                seen.add((src,dst))
                candidate=[p.copy() for p in pieces]
                candidate[i][src]-=1
                candidate[i][dst]+=1
                yield candidate

def replacements(main,pieces):
    """Change a starting line without losing upgrades or duplicating the main stat."""
    seen=set()
    for i,piece in enumerate(pieces):
        for src,n in piece.items():
            if n!=1:continue
            for dst in high:
                if dst==main[i] or dst in piece or (src,dst) in seen:continue
                # Only equivalent totals matter to gcsim. Check legality before deduplication.
                seen.add((src,dst))
                candidate=[p.copy() for p in pieces]
                del candidate[i][src]
                candidate[i][dst]=1
                yield candidate

def hp_moves(pieces):
    """Sweep legal HP/CRIT trades beyond the initial single-upgrade search.

    Hold four starting substats fixed. When a circlet excludes the destination,
    shift through the third stat on another piece instead. The intermediate
    steps do not have to outperform the starting point.
    """
    core=('hp%','cr','cd')
    for src in (*core,'er','em'):
        for dst in core:
            if src==dst:continue
            work=[p.copy() for p in pieces]
            def move(source,target):
                return next((p for p in work if p[source]>1 and p[target]),None)
            while True:
                direct=move(src,dst)
                if direct is not None:
                    direct[src]-=1
                    direct[dst]+=1
                else:
                    for via in core:
                        if via in (src,dst):continue
                        a,b=move(src,via),move(via,dst)
                        if a is not None and b is not None:
                            a[src]-=1
                            a[via]+=1
                            b[via]-=1
                            b[dst]+=1
                            break
                    else:break
                yield [p.copy() for p in work]

def balanced_gains(forward,reference,without_er,removed):
    """ER at a rotation breakpoint may have no forward gain but a real cost to remove."""
    result=forward.copy()
    if removed>0 and reference>0:
        loss=max(0,1-without_er/reference)*4/removed
        # Treat a threshold as useful, without letting a single missed burst
        # suppress every other stat on a damage build.
        limit=max((forward[k] for k in weight_labels if k!='er'),default=0)
        result['er']=max(result['er'],min(loss,limit))
    return result

# Seeded gcsim runs are deterministic, so independent candidates can run side by side
# without changing any result. BUILDVERSE_GC_PARALLEL sets how many run at once.
PARALLEL=max(1,int(os.environ.get('BUILDVERSE_GC_PARALLEL','2')))
worker=threading.local()
def parallel(f,items):
    items=list(items)
    if PARALLEL<2 or len(items)<2:return [f(x) for x in items]
    def run_one(item):
        worker.active=True
        return f(item)
    with ThreadPoolExecutor(min(PARALLEL,len(items))) as pool:return list(pool.map(run_one,items))
def search(name,lines,element,run):
    sets='\n'.join(x for x in lines if re.search(r'\badd\s+set',x))+'\n'
    main=main_choices('\n'.join(lines),element)
    def gear(m,p=()):
        return sets+stats_line(name,m,p)
    cache={}
    def prefetch(texts):
        todo=list(dict.fromkeys(t for t in texts if t not in cache))
        for t,d in zip(todo,parallel(lambda t:run(t,96)['damage'],todo)):cache[t]=d
    def trial(text):
        if text not in cache:cache[text]=run(text,96)['damage']
        return cache[text]
    def confirm(finalists,batch):
        # Same pick as max(finalists,key=...): the first of the highest damage.
        damage=parallel(lambda t:run(t,256,batch)['damage'],finalists)
        return finalists[damage.index(max(damage))]
    def probe(text,rolls):
        prefetch([text]+[text+f'{name} add stats {k}={high[k]*rolls:.7f};\n' for k in high])
        base=trial(text)
        return {k:max(0,trial(text+f'{name} add stats {k}={high[k]*rolls:.7f};\n')/base-1)
                for k in high}
    # The search is independent of the imported equipment. Gear advice instead
    # uses the imported set and stats, so capped CRIT and ER can lose value.
    def reference(m,rolls):
        return sets+reference_line(name,m,rolls)
    weights=probe(reference(main,free_rolls()),6)
    # Search alternative main stats around the preset. Keep the chosen mains
    # fixed across the three anchors so the only change is the roll budget.
    primary=max(['atk%','hp%','def%','em','er'],key=weights.get)
    variants=[main,main[:2]+[primary]+main[3:],main[:4]+['cr'],main[:4]+['cd'],main[:3]+[element+'%']+main[4:]]
    def best(m):
        candidates=[]
        for j in range(6):
            w=weights.copy()
            w['cr']*=[1,.4,1.6,1,.8,0][j]
            w['cd']*=[1,1.4,.7,1,1,1.5][j]
            if j==3:w[primary]*=2
            if j==4:w['er']*=2
            p=plan(m,w)
            candidates.append(p)
        unique={gear(m,p):p for p in candidates}
        prefetch(unique)
        top=max(unique,key=trial)
        # Refine the winner with legal one-upgrade moves. Keep the original
        # finalist in the independent confirmation round to limit search noise.
        current=top
        for _ in range(3):
            for p in transfers(m,unique[current]):
                unique.setdefault(gear(m,p),p)
            prefetch(unique)
            winner=max(unique,key=trial)
            if current==winner:break
            current=winner
        finalists=sorted(unique,key=trial,reverse=True)[:3]
        if top not in finalists:finalists.append(top)
        incumbent=confirm(finalists,6)
        # The old winner remains eligible. Explore missing starting lines,
        # then redistribute upgrades into newly available stats.
        expanded={}
        for layout in replacements(m,unique[incumbent]):
            expanded.setdefault(gear(m,layout),layout)
        if not expanded:return incumbent,unique[incumbent],incumbent,unique[incumbent]
        prefetch(expanded)
        for candidate in sorted(expanded,key=trial,reverse=True)[:2]:
            for layout in transfers(m,expanded[candidate]):
                expanded.setdefault(gear(m,layout),layout)
        prefetch(expanded)
        challengers=sorted(expanded,key=trial,reverse=True)[:3]
        winner=confirm([incumbent,*challengers],8)
        return winner,unique[incumbent] if winner==incumbent else expanded[winner],incumbent,unique[incumbent]
    secondary=max(['atk%','hp%','def%','em'],key=weights.get)
    for i,choices in [(2,['er',secondary]),(3,[secondary,'em']),(4,[secondary])]:
        variants.extend(main[:i]+[v]+main[i+1:] for v in choices)
    def merit(m):
        return trial(reference(m,heuristic_rolls(m,weights)))
    def search_reference(m):
        # Local search on the simulated damage, one roll at a time, from the
        # linear starting point. Fribbels searches its distributions the same way.
        useful=[k for k in high if weights[k]>0] or list(high)
        rolls=heuristic_rolls(m,weights)
        seen={reference(m,rolls):rolls}
        for _ in range(12):
            moves=list(reference_moves(m,rolls,useful))
            for r in moves:seen.setdefault(reference(m,r),r)
            prefetch(reference(m,r) for r in [rolls,*moves])
            top=max([rolls,*moves],key=lambda r:trial(reference(m,r)))
            if top is rolls:break
            rolls=top
        finalists=sorted(seen,key=trial,reverse=True)[:3]
        text=confirm(finalists,5)
        return text,seen[text]
    candidates=list(dict.fromkeys(map(tuple,variants)))
    prefetch(reference(m,heuristic_rolls(m,weights)) for m in candidates)
    main=list(max(candidates,key=merit))
    # A second pass allows multiple simultaneous changes to the preset.
    for i,choices in [(2,[secondary,'er']), (3,[secondary,element+'%']), (4,['cr','cd',secondary])]:
        options=[main]+[main[:i]+[k]+main[i+1:] for k in choices]
        prefetch(reference(m,heuristic_rolls(m,weights)) for m in options)
        main=max(options,key=merit)
    def baseline(m):
        return run(gear(m),1000,2)
    # A main-stat-only build has no ER substats. Repair just that anchor.
    # Requiring ER sands on the two high-budget builds can depress the ceiling.
    zero_mains,z=sustainable_mains(main,baseline(main),baseline)
    normal,p1=search_reference(main)
    perfect,p2,incumbent,initial_layout=best(main)
    # Grade artifacts with weights measured at the balanced 100% build.
    forward=probe(normal,4)
    reduced=p1.copy()
    reduced['er']-=2
    removed=QUALITY*(effective_rolls(main,'er',p1['er'])-effective_rolls(main,'er',reduced['er']))
    character_weights=auto_weights(balanced_gains(forward,trial(normal),trial(reference(main,reduced)),removed))
    jobs=[(normal,1000,3),(perfect,1000,4)]
    if perfect!=incumbent:jobs.append((incumbent,1000,4))
    b,c,*previous=parallel(lambda job:run(*job),jobs)
    # Recheck both on the same final seeds. Never lower the previous ceiling.
    if previous and previous[0]['damage']>=c['damage']:
        c=previous[0]
        p2=initial_layout
    if character_weights.get('HP%',0)>0 and character_weights.get('CRIT Rate',0)>0:
        # Keep the stronger of the original finalists as the floor. A rotation
        # that stalls after trading away recharge cannot replace a valid ceiling.
        layouts={gear(main,p):p for p in hp_moves(p2)}
        prefetch(layouts)
        candidates=sorted(layouts,key=trial,reverse=True)[:3]
        original=gear(main,p2)
        if candidates:
            winner=confirm([original,*candidates],9)
            if winner!=original:
                challenger=run(winner,1000,4)
                if challenger['damage']>c['damage'] and not rotation_issue([challenger]):
                    c,p2=challenger,layouts[winner]
    anchors=[x['damage'] for x in [z,b,c]]
    return dict(autoWeights=character_weights,reference=b,zero=z,ceiling=c,baseline=anchors[0],benchmark=anchors[1],max=anchors[2],
        mains=main,zeroMains=zero_mains,allocations=dict(benchmark=dict(p1),ceiling=p2))

def evaluate(name,lines,element,run,actual,equipped,reuse=None):
    # References depend on the rotation and lead equipment, never the player's
    # artifact stats (except manual rotations, which supply their own lines).
    def compute():return search(name,lines,element,run)
    result=dict(reuse(compute) if reuse else compute())
    z,b,c=(result[k] for k in ('zero','reference','ceiling'))
    anchors=[x['damage'] for x in (z,b,c)]
    # Always remeasure advice against this build with the same batch-0 draws.
    probes=[equipped]+[equipped+f'{name} add stats {k}={high[k]*3:.7f};\n' for k in high]
    base,*values=parallel(lambda t:run(t,96)['damage'],probes)
    result.update(gains={k:max(0,v/base-1) for k,v in zip(high,values)},ratio=100*actual['damage']/b['damage'])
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
    # Waits reported by gcsim apply to the build and all three references,
    # which share one team and rotation, so they are shown as notes.
    if margin>10:
        reason='Sampling uncertainty exceeds 10 points. Try another rotation.'
    return guard(dict(result,score=score,grade=grade(score),margin=margin),reason)

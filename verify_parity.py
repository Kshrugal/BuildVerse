"""Prepare and verify the mixed-gear snapshot without installing either engine."""
import json, math
from pathlib import Path
from statistics import median
import sys

SNAPSHOT=Path(__file__).parent/'docs/mixed-gear.json'
ORIGINAL={'Saber','Archer','Acheron','Seele (enhanced)','Dr. Ratio',
          'raidenshogun','yoimiya','arlecchino','yaemiko','ganyu','kamisatoayaka'}


def compact(rows):
    cases={}
    for r in rows:
        c=cases.setdefault(r['name'],dict(game=r['game'],scale=r['scale'],trials={}))
        if 'key' in r:
            if 'key' in c:raise ValueError('Duplicate preset')
            c.update(r)
        else:
            if r['i'] in c['trials']:raise ValueError('Duplicate trial')
            c['trials'][r['i']]=[round(r['x'],6),round(r['score'],5) if r['score'] is not None else r['reason']]
    for name,c in cases.items():
        if set(c['trials'])!=set(range(64)):raise ValueError('Incomplete trials for '+name)
        c['trials']=[c['trials'][i] for i in range(64)]
    return cases


def valid(c):
    return [(x,y) for x,y in c['trials'] if isinstance(y,(float,int))]


def controlled(cases):
    """Replay the original GI damage at the expanded ceiling without resampling."""
    groups={'gi':{},'hsr':{}}
    with SNAPSHOT.with_name('high-end-parity.jsonl').open() as source:
        rows=list(map(json.loads,source))
    if len(rows)!=240:raise ValueError('Original grid incomplete')
    for r in rows:
        if r['setup']=='E6':continue
        score=r['score']
        if r['game']=='gi':
            c=cases[r['name']]
            if c['mains']!=r['mains'] or c['key']!=r['setup'] or c['reason']:
                raise ValueError('Preset changed, rerun the controlled grid')
            if not all(math.isclose(c[k],a,rel_tol=1e-8) for k,a in zip(('base','ref','old'),r['anchors'])):
                raise ValueError('Reference changed, rerun the controlled grid')
            if score>100:
                score=100+(score-100)*(c['old']-c['ref'])/(c['new']-c['ref'])
        by_budget=groups[r['game']].setdefault(r['name'],{})
        by_budget[r['budget']]=max(by_budget.get(r['budget'],0),score)
    for game,group in groups.items():
        a,b=(median(v[i] for v in group.values()) for i in (6,7))
        if not a<140<b:raise ValueError('140% outside measured median range')
        print(game,'controlled medians',round(a,2),round(b,2),'estimated crossing',round(6+(140-a)/(b-a),3))

def energy(cases,rows):
    for name in ('neuvillette','xiao','aratakiitto','diluc'):
        group=[r for r in rows if r['name']==name]
        if len(group)!=17 or set(r.get('i') for r in group)!={None,*range(16)}:
            raise ValueError('Incomplete ER probe for '+name)
        meta=next(r for r in group if 'key' in r)
        for key in ('base','ref','new'):
            if not math.isclose(meta[key],cases[name][key],rel_tol=1e-8):
                raise ValueError('Unmatched references for '+name)
        for r in group:
            if 'i' not in r:continue
            x=cases[name]['trials'][r['i']][0]
            if abs(x-r['x'])>1e-6:raise ValueError('Target rolls changed')
            if r['score'] is None and not r['reason']:raise ValueError('Missing reason')
        passed=sum(r.get('score') is not None for r in group)
        print(name,'first 16 valid before/after ER',len(valid(dict(trials=cases[name]['trials'][:16]))),passed)

def verify(cases):
    for game,n in [('gi',24),('hsr',16)]:
        group=[c for c in cases.values() if c['game']==game]
        if len(group)!=n:raise ValueError('Coverage changed for '+game)
        for c in group:
            if len(c['trials'])!=64:raise ValueError('Incomplete snapshot')
            if game=='gi':
                if not c['new']>=c['old']>0:raise ValueError('Weaker ceiling')
                if valid(c) and not c['base']<c['ref']<c['new']:raise ValueError('Invalid anchors')
                if c['reason'] and valid(c):raise ValueError('Invalid reference scored')
            for x,y in c['trials']:
                if not 0<x<=9:raise ValueError('Invalid roll count')
                if not (isinstance(y,str) and y or isinstance(y,(float,int)) and 0<=y<=200):
                    raise ValueError('Missing score or exclusion reason')
        print(game,n,'cases',sum(len(valid(c)) for c in group),'valid of',n*64)
    for name,c in cases.items():
        if len(valid(c))<64:print(name,'excluded',64-len(valid(c)))
    # Select by input investment, not by observed score. A character gets one
    # vote per band. No extrapolation or cross-role matching.
    for scale,holdout in [('atk%',False),('atk%',True),('hp%',False)]:
        for lo in (5.4,5.8,6.2):
            results=[]
            for game in ('gi','hsr'):
                values=[]
                for name,c in cases.items():
                    if c['game']!=game or c['scale']!=scale or (holdout and name in ORIGINAL):continue
                    points=[y for x,y in valid(c) if lo<=x<round(lo+.4,1)]
                    if len(points)>=3:values.append(median(points))
                results.append((len(values),round(median(values),2) if len(values)>=3 else None))
            print(scale,'new' if holdout else 'all',lo,results)
    for game in ('gi','hsr'):
        near=[]
        for c in cases.values():
            if c['game']!=game or c['scale']!='atk%':continue
            points=[x for x,y in valid(c) if 135<=y<=145]
            if len(points)>=3:near.append(median(points))
        print(game,'ATK/CRIT near 140',len(near),'characters',round(median(near),3))
    controlled(cases)
    if not ORIGINAL.issubset(cases):raise ValueError('Missing control')
    if not all(len(valid(cases[n]))>=32 for n in ORIGINAL):
        raise ValueError('Insufficient scored control trials')
    return cases


def verify_hp(cases):
    data=json.loads(SNAPSHOT.with_name('hp-check.json').read_text())
    before,after=data['before'],data['after']
    games=[('yelan','hutao','furina'),('Blade','Castorice','Mydei')]
    def replay(name,score):
        if name in games[1] or score<=100:return score
        prev=cases[name]
        return 100+(score-100)*(prev['new']-prev['ref'])/(data['anchors'][name]['ceiling']-prev['ref'])
    for n,ref in data['anchors'].items():
        prev=cases[n]
        if not (math.isclose(prev['ref'],ref['reference']) and math.isclose(prev['base'],ref['zero'])
                and ref['ceiling']>=prev['new'] and ref['mains']==prev['mains']):
            raise ValueError('HP reference changed or ceiling fell for '+n)
        if len(ref['layout'])!=5:raise ValueError('Missing artifact')
        for p,m in zip(ref['layout'],ref['mains']):
            if m in p or len(p)!=4 or sum(p.values())!=9 or min(p.values())<1:
                raise ValueError('Invalid artifact layout')
    for n in sum(games,()):
        if len(before[n])!=6 or len(after[n])!=6:raise ValueError('Missing HP condition')
        for a,b in zip(before[n],after[n]):
            if not math.isclose(replay(n,a),b,abs_tol=.0001):
                raise ValueError('HP replay disagrees for '+n)
    for label,scores in [('before',before),('after',after)]:
        paired=[median(median(column) for column in zip(*(scores[n] for n in group))) for group in games]
        mixed=[median(median(replay(n,y) if label=='after' else y for x,y in valid(cases[n])
                             if 5.8<=x<6.2) for n in group) for group in games]
        print(label,'HP mixed gap',round(mixed[0]-mixed[1],2),'matched gap',round(paired[0]-paired[1],2))

if __name__=='__main__':
    if sys.argv[1:]==['--record']:
        cases=verify(compact(map(json.loads,sys.stdin)))
        SNAPSHOT.write_text(json.dumps(cases,sort_keys=True,allow_nan=False)+'\n')
    else:
        cases=verify(json.loads(SNAPSHOT.read_text()))
        verify_hp(cases)
        with SNAPSHOT.with_name('energy-check.jsonl').open() as source:
            energy(cases,list(map(json.loads,source)))

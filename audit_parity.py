"""Score a sample of public builds from both games for the grade parity audit.

Usage: python3 audit_parity.py SAMPLE_DIR OUT.jsonl
SAMPLE_DIR holds raw Enka (gi-UID.json) and Mihomo (hsr-UID.json) responses.
Each line of OUT records the DPS benchmark and the weights used for piece grades.
"""
import sys,json,glob,os,subprocess
from concurrent.futures import ThreadPoolExecutor
import server,combat

def jobs(folder):
    for f in sorted(glob.glob(os.path.join(folder,'*-*.json'))):
        if not os.path.basename(f).startswith(('hsr-','gi-')):continue
        game,uid=os.path.basename(f)[:-5].split('-')
        raw=json.load(open(f))
        p=server.hsr(raw) if game=='hsr' else server.genshin(raw)
        src={str(x['id']):x for x in raw['characters']} if game=='hsr' else {str(x['avatarId']):x for x in raw.get('avatarInfoList',[])}
        for c in p['chars']:
            gear=list(c['gear'].values()) if isinstance(c['gear'],dict) else c['gear']
            pieces=6 if game=='hsr' else 5
            if len(c['gear'])<pieces or not c.get('weapon'):continue
            if any(g[5]!=5 or g[1]<(15 if game=='hsr' else 20) for g in (c['gear'].values() if isinstance(c['gear'],dict) else c['gear'])):continue
            yield game,uid,c,src[c['id']]

def score(job):
    game,uid,c,raw=job
    try:
        if game=='hsr':
            s=combat.starrail(raw,'default')
            weights=HSR_WEIGHTS.get(c['id']);mains=HSR_MAINS.get(c['id'])
        else:
            s=combat.gi(c,raw,'')
            weights=s.get('autoWeights');m=s.get('mains')
            labels={'cr':'CRIT Rate','cd':'CRIT DMG','atk%':'ATK%','hp%':'HP%','def%':'DEF%','em':'Elemental Mastery','er':'Energy Recharge','heal':'Healing Bonus','phys%':'Physical DMG'}
            mains=m and {i:[labels.get(m[i],m[i].removesuffix('%').capitalize()+' DMG')] for i in (2,3,4)}
    except Exception as e:
        s={'error':str(e)};weights=mains=None
    return dict(game=game,uid=uid,name=c['name'],id=c['id'],gear=c['gear'],weights=weights,mains=mains,
        score=s.get('score'),grade=s.get('grade'),share=(s.get('actual') or {}).get('damage',0)/max(1,(s.get('actual') or {}).get('teamDamage',0)) if game=='gi' else None,unranked=s.get('unranked'),error=s.get('error'))

if __name__=='__main__':
    root=os.path.dirname(os.path.abspath(__file__))
    HSR_WEIGHTS=json.load(open(os.path.join(root,'hsr-weights.json')))
    HSR_MAINS=json.load(open(os.path.join(root,'hsr-mains.json')))
    todo=list(jobs(sys.argv[1]))
    print(len(todo),'builds',flush=True)
    with open(sys.argv[2],'a') as out, ThreadPoolExecutor(2) as pool:
        for r in pool.map(score,todo):
            out.write(json.dumps(r)+'\n');out.flush()
            print(r['game'],r['name'],r['score'],r['error'] or r['unranked'] or '',flush=True)

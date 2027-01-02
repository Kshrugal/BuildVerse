"""Source-native leaderboard results. Never infer population ranks from truncated rows."""
import base64
import gzip
import hashlib
import io
import json
import math
import re
import subprocess
import threading
import time
from pathlib import Path

FRIBBELS = 'https://fribbels.github.io/hsr-optimizer/leaderboard/leaderboard.json'
AKASHA = 'https://akasha.cv/api/getCalculationsForUser/'
CACHE = Path(__file__).parent / '.cache'
_lock = threading.Lock()
_retry = {}


def candidate(uid, character):
    # Same public lookup as Fribbels' leaderboardBrowserHash.ts.
    digest = hashlib.sha256(uid.encode()).hexdigest()
    return hashlib.sha256(json.dumps(f'{digest}#{character}').encode()).hexdigest()[:12]


def fribbels(snapshot, uid, character, catalog):
    packed = snapshot['characters'].get(character)
    result = dict(generated=snapshot['generatedAt'], depth=snapshot.get('topNPublic',100), boards=[])
    if not packed:
        return result
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(packed,validate=True))) as raw:
        configs=json.loads(raw.read(32*1024*1024))['configs']
    key=candidate(uid,character)
    for kind,config in configs.items():
        for team,board in config['teamsById'].items():
            entries=board['entries']
            total=int(board['totalEntries'])
            if total<len(entries):raise ValueError('Inconsistent Fribbels board.')
            scores=[]
            mine=None
            for i,e in enumerate(entries,1):
                score=float(e['score'])*100
                if not math.isfinite(score) or score<150 or (scores and score>scores[-1]) or e['rank']!=i:
                    raise ValueError('Unexpected Fribbels ranking format.')
                scores.append(score)
                if e['candidateId']==key:mine=dict(rank=i,score=score)
            result['boards'].append(dict(mode=kind,team=[catalog.get(k,{}).get('name',k) for k in team.split('|')],
                total=total,published=len(scores),mine=mine,first=scores[0] if scores else None,
                milestones=[[i,scores[i-1]] for i in (10,50,100,500) if i<len(scores)],
                cutoff=scores[-1] if scores else None))
    return result


def akasha(payload,uid):
    rows=payload.get('data') if isinstance(payload,dict) else payload
    if not isinstance(rows,list) or len(rows)>500:raise ValueError('Expected Akasha calculations JSON.')
    parsed={}
    for row in rows:
        if str(row.get('uid'))!=uid:raise ValueError('This Akasha file belongs to a different UID.')
        if row.get('isHidden'):continue
        cid=str(row['characterId'])
        calculations=row.get('calculations') or {}
        if isinstance(calculations,dict):calculations=list(calculations.values())
        if not isinstance(calculations,list):raise ValueError('Invalid Akasha category data.')
        for item in calculations:
            if not isinstance(item,dict) or item.get('hidden') or item.get('isHidden'):continue
            label=str(item.get('ranking','')).strip()
            if not re.fullmatch(r'~?[0-9,]+',label):continue
            try:
                rank=int(label.lstrip('~').replace(',',''))
                count=int(item.get('outOf',0))
                value=float(item['result']) if item.get('result') is not None else None
            except (TypeError,ValueError,OverflowError):continue
            code=str(item.get('calculationId') or item.get('id'))
            if not (0<rank<=count and re.fullmatch('[0-9]{1,20}',code)):continue
            if value is not None and not math.isfinite(value):continue
            weapon=item.get('weapon') or {}
            variant=item.get('variant') or {}
            entry=dict(rank=rank,total=count,result=value,code=code,approx=label.startswith('~'),
                name=str(item.get('name') or item.get('short') or code)[:140],
                variant=str(variant.get('displayName') or variant.get('name') or '')[:60],
                variantId=str(variant.get('name') or '')[:60],
                weapon=str(weapon.get('name',''))[:100],refine=str(weapon.get('refinement') or '')[:4])
            group=parsed.setdefault(cid,[])
            if entry not in group:group.append(entry)
    return parsed


def fetch(url):
    # No browser cookies, credentials, challenge handling or background crawling.
    r=subprocess.run(['curl','--silent','--max-time','25','--max-filesize','33554432',
        '--user-agent','BuildVerse/0.5 (github.com/Kshrugal/BuildVerse)',
        '--write-out','\n%{http_code}',url],capture_output=True,timeout=30)
    body,_,status=r.stdout.rpartition(b'\n')
    if status in (b'403',b'429') and url.startswith(AKASHA):
        raise ValueError('Akasha requires browser verification or has limited requests. Open your calculations and load the JSON below.')
    if status!=b'200' or r.returncode:raise ValueError('Leaderboard unavailable. Try again later.')
    return json.loads(body)


def path_for(game,uid):
    return CACHE/('fribbels-board.json' if game=='hsr' else f'akasha-board-{uid}.json')


def forget(game,uid):
    if game=='gi':
        with _lock:path_for(game,uid).unlink(missing_ok=True)


def lookup(game,uid,character,catalog,payload=None):
    if not re.fullmatch('[0-9]{9,10}',uid):raise ValueError('Invalid UID.')
    hsr=game=='hsr'
    path=path_for(game,uid)
    ttl=6*3600 if hsr else 1800
    now=time.time()
    stale=False
    with _lock:
        cached=None
        if path.exists():
            try:cached=json.loads(path.read_bytes())
            except (ValueError,OSError):pass
        try:
            if payload is not None or not cached or now-cached['at']>ttl:
                if payload is None:
                    until,msg=_retry.get(game,(0,''))
                    if now<until:raise ValueError(msg)
                    raw=fetch(FRIBBELS if hsr else AKASHA+uid)
                else:
                    if hsr:raise ValueError('Only Akasha files are supported.')
                    raw=payload
                if hsr:
                    if not isinstance(raw.get('characters'),dict) or not raw.get('generatedAt'):
                        raise ValueError('Unexpected Fribbels response.')
                    data=raw
                else:data=akasha(raw,uid)
                new=dict(at=now,data=data,manual=payload is not None)
                tmp=path.with_suffix('.tmp')
                tmp.write_text(json.dumps(new,allow_nan=False))
                tmp.chmod(0o600)
                tmp.replace(path)
                cached=new
        except (ValueError,OSError,subprocess.TimeoutExpired,TypeError,KeyError,AttributeError,OverflowError) as exc:
            msg=str(exc) if type(exc) is ValueError else 'Unexpected leaderboard response.'
            if payload is not None:raise ValueError(msg) from exc
            if now>=_retry.get(game,(0,''))[0]:_retry[game]=(now+300,msg)
            if not cached:raise ValueError(msg) from exc
            stale=True
    if hsr:
        result=fribbels(cached['data'],uid,character,catalog)
    else:result=dict(boards=cached['data'].get(character,[]))
    return dict(**result,stale=stale,at=cached['at'],manual=cached['manual'])

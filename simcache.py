"""Persistent sim result cache in Google Cloud Storage, for the hosted site only.

Each object is named by a SHA-256 of the full sim input (gear, weapon, level, talents,
constellation, team, teammate builds, rotation, preset and role) plus a version salt, and
holds only the result JSON. No UID, player name, session key or file identifier is stored.
Every failure falls back to running the sim."""
import functools, hashlib, json, os, threading, time, urllib.parse, urllib.request
from pathlib import Path
import combat

# Bump when scoring changes in a way the salt below can't see.
SCORING_VERSION='1'
GCSIM_COMMIT='f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451'
FRIBBELS_COMMIT='56c2d970d4a260047a5aa11bc257174734efb879'
# Fields that change between lookups of the same build without changing the sim.
VOLATILE={'seen','origin','member','fetched'}
bucket=os.environ.get('BUILDVERSE_SIM_CACHE_BUCKET','') if os.environ.get('BUILDVERSE_HOSTED')=='1' else ''

def _digest(paths):
    h=hashlib.sha256()
    for p in map(Path,paths):
        h.update(p.name.encode()+b'\0')
        h.update(p.read_bytes() if p.is_file() else b'missing')
    return h.hexdigest()
@functools.cache
def salt():
    """Scoring version, engine pins, the engine binaries and the scoring code and data."""
    root,eng=combat.root,combat.eng
    return '|'.join([SCORING_VERSION,GCSIM_COMMIT,FRIBBELS_COMMIT,
        _digest([eng/'seeded',eng/'fribbels/.leaderboard-build/runLeaderboard.js']),
        _digest([root/n for n in ('combat.py','benchmark.py','accounts.py','affixes.json','items.json','hsr-weights.json','hsr-mains.json')])])
def key(game,c,raw,edit,choice,role):
    build={k:v for k,v in (c or {}).items() if k not in VOLATILE}
    text=json.dumps([salt(),game,build,raw,edit,choice,role],sort_keys=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()

_token=[None,0.0]
_token_lock=threading.Lock()
def _auth():
    with _token_lock:
        if _token[0] and _token[1]>time.time()+60:return _token[0]
        req=urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token',headers={'Metadata-Flavor':'Google'})
        with urllib.request.urlopen(req,timeout=2) as r:data=json.loads(r.read())
        _token[:]=[data['access_token'],time.time()+data['expires_in']]
        return _token[0]
def _name(k):
    return 'sims/'+k+'.json'
def _download(k):
    url=f'https://storage.googleapis.com/storage/v1/b/{bucket}/o/{urllib.parse.quote(_name(k),safe="")}?alt=media'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':'Bearer '+_auth()}),timeout=3) as r:
        return json.loads(r.read())
def _upload(k,body):
    url=f'https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name={urllib.parse.quote(_name(k),safe="")}'
    req=urllib.request.Request(url,body,{'Authorization':'Bearer '+_auth(),'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=10) as r:r.read()
def get(k):
    if not bucket:return None
    try:
        result=_download(k)
        return result if isinstance(result,dict) else None
    except Exception:
        return None
def put(k,result):
    """Write in the background; a failed write only costs a future cache miss."""
    if not bucket:return None
    body=json.dumps(result,allow_nan=False).encode()
    def send():
        try:_upload(k,body)
        except Exception:pass
    thread=threading.Thread(target=send,daemon=True)
    thread.start()
    return thread

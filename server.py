import json, re, time, subprocess, threading, webbrowser, sys, os, tempfile, gzip, hashlib, secrets, ipaddress
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from collections import Counter
from collections import OrderedDict
import combat, accounts, benchmark, simcache

root=Path(__file__).resolve().parent
# Hosted mode (BUILDVERSE_HOSTED=1) serves the public web version: nothing a visitor
# sends is written to disk, lookups are rate limited and engine runs are queued.
hosted=os.environ.get('BUILDVERSE_HOSTED')=='1'
cache=Path(os.environ.get('BUILDVERSE_CACHE') or ('/tmp/buildverse-cache' if hosted else root/'.cache'))
cache.mkdir(parents=True,exist_ok=True)
names=json.loads((root/'names.json').read_text())
items=json.loads((root/'items.json').read_text())
chars=json.loads((root/'characters.json').read_text())
labels=dict(hp='HP',atk='ATK',defense='DEF',spd='SPD',crit_rate='CRIT Rate',crit_dmg='CRIT DMG',effect_hit='Effect Hit Rate',effect_res='Effect RES',break_dmg='Break Effect')
labels['def']=labels.pop('defense')
def hsr_gear(relics):
    def aff(s):
        k=s['field']
        name=labels.get(k,s['name'].replace(' Boost',''))
        if k in ('hp','atk','def') and s['percent']: name+='%'
        return [name,s['display'],s.get('count',0),s['value']*(100 if s['percent'] else 1)]
    return {r['type']-1:[r['icon'],r['level'],r['set_name'],aff(r['main_affix']),list(map(aff,r['sub_affix'])),r['rarity']] for r in relics}
def hsr(data):
    out=[]
    for c in data['characters']:
        totals=Counter()
        for a in c['attributes']+c['additions']: totals[a['field']]+=a['value']
        def stat(k):
            v=totals[k]
            if k in ['hp','atk','def']:return str(int(v))
            if k=='spd':return f'{v:.1f}'
            return f'{int(v*1000+1e-5)/10:.1f}%'
        dmg=c['element']['id'].lower()+'_dmg'
        if dmg=='thunder_dmg' and 'lightning_dmg' in totals:dmg='lightning_dmg'
        stats=[[labels.get(k,c['element']['name']+' DMG'),stat(k)] for k in ['hp','atk','def','spd','crit_rate','crit_dmg','effect_hit','effect_res','break_dmg',dmg]]
        gear=hsr_gear(c['relics'])
        w=c.get('light_cone')
        out.append(dict(name=c['name'],id=c['id'],icon=c['icon'],art=c['portrait'],element=c['element']['name'],symbol=c['element']['icon'],path=c['path']['icon'],stars=c['rarity'],lv=c['level'],rank='E'+str(c['rank']),stats=stats,gear=gear,weapon=[w['portrait'],w['name'],'S'+str(w['rank']),w['level']] if w else None))
    return dict(name=data['player']['nickname'],chars=out)
props={2:'HP',3:'HP%',5:'ATK',6:'ATK%',8:'DEF',9:'DEF%',20:'CRIT Rate',22:'CRIT DMG',23:'Energy Recharge',24:'Elemental Mastery',26:'Healing Bonus',30:'Physical DMG',40:'Pyro DMG',41:'Electro DMG',42:'Hydro DMG',43:'Dendro DMG',44:'Anemo DMG',45:'Geo DMG',46:'Cryo DMG'}
codes=dict(zip('HP HP_PERCENT ATTACK ATTACK_PERCENT DEFENSE DEFENSE_PERCENT CRITICAL CRITICAL_HURT CHARGE_EFFICIENCY ELEMENT_MASTERY HEAL_ADD PHYSICAL_ADD_HURT FIRE_ADD_HURT ELEC_ADD_HURT WATER_ADD_HURT GRASS_ADD_HURT WIND_ADD_HURT ROCK_ADD_HURT ICE_ADD_HURT'.split(),props))
def genshin(data):
    out=[]
    for c in data.get('avatarInfoList',[]):
        cid=str(c['avatarId'])
        info=chars.get(cid+'-'+str(c.get('skillDepotId')),chars.get(cid,{}))
        name=names.get(str(info.get('NameTextMapHash')),'Traveler' if cid in ('10000005','10000007') else cid)
        icon=info.get('SideIconName','').replace('_Side_','_')
        p=c['fightPropMap']
        stats=[[props[k],str(round(p.get(str(i),0)))] for k,i in [(2,2000),(5,2001),(8,2002),(24,24)]]
        el={'Fire':40,'Electric':41,'Water':42,'Grass':43,'Wind':44,'Rock':45,'Ice':46}.get(info.get('Element'),40)
        for i in dict.fromkeys([20,22,23,el,30,26]):
            stats.append([props[i],f"{p.get(str(i),0)*100:.1f}%"])
        gear={}; weapon=None
        for e in c.get('equipList',[]):
            f=e['flat']
            if 'weapon' in e:
                w=e['weapon']
                weapon=[f['icon'],items['weapons'].get(str(e['itemId'])) or names.get(str(f.get('nameTextMapHash')),f['icon']),'R'+str(1+next(iter(w.get('affixMap',{}).values()),0)),w['level']]
                continue
            r=e['reliquary']
            counts=Counter(i//10%100 for i in r.get('appendPropIdList',[]))
            def aff(s):
                code=s.get('appendPropId',s.get('mainPropId'))[11:]
                k=codes.get(code)
                v=s['statValue']
                line=[props.get(k,code),str(v)+('' if k in (2,5,8,24) else '%'),counts[k],v]
                units=combat.verified_units(line,r.get('appendPropIdList',[])) if f['rankLevel']==5 and counts[k] else None
                return [*line,units]
            slot='BRACER NECKLACE SHOES RING DRESS'.split().index(f['equipType'][6:])
            gear[slot]=[f['icon'],r['level']-1,items['sets'].get(str(f.get('setId'))) or names.get(str(f.get('setNameTextMapHash')),'Artifact'),aff(f['reliquaryMainstat']),list(map(aff,f.get('reliquarySubstats',[]))),f['rankLevel']]
        out.append(dict(name=name,id=cid,icon=icon,art=icon.replace('UI_AvatarIcon','UI_Gacha_AvatarImg'),element=props[el].split()[0],stars=4 if info.get('QualityType')=='QUALITY_PURPLE' else 5,lv=c['propMap']['4001']['ival'],rank='C'+str(len(c.get('talentIdList',[]))),stats=stats,gear=gear,weapon=weapon))
    return dict(name=data.get('playerInfo',{}).get('nickname','Traveler'),chars=out)
def fetch(url):
    return subprocess.check_output(['curl','-fsS','--proto','=https','--max-time','20','--max-filesize','25000000','-A','BuildVerse/1.0 (showcase)' if hosted else 'BuildVerse/1.0 (local showcase)',url])
class TTLCache:
    """Thread-safe TTL + LRU cache. With frozen=True values are stored as JSON and every
    get returns a fresh copy, so one request can never change what another one reads."""
    def __init__(self,ttl,size,frozen=False):
        self.ttl,self.size,self.frozen,self.data,self.lock=ttl,size,frozen,OrderedDict(),threading.Lock()
    def get(self,key):
        with self.lock:
            hit=self.data.get(key)
            if hit is None:return None
            if hit[0]<time.time():
                del self.data[key]
                return None
            self.data.move_to_end(key)
            value=hit[1]
        return json.loads(value) if self.frozen else value
    def put(self,key,value,ttl=None):
        if self.frozen:value=json.dumps(value,allow_nan=False)
        with self.lock:
            self.data[key]=(time.time()+(ttl or self.ttl),value)
            self.data.move_to_end(key)
            while len(self.data)>self.size:self.data.popitem(last=False)
    def pop(self,key):
        with self.lock:self.data.pop(key,None)
    def clear(self):
        with self.lock:self.data.clear()
class EngineQueue:
    """At most `slots` engine runs at once; a few more wait, the rest are turned away."""
    def __init__(self,slots,waiting,wait):
        self.slots=threading.BoundedSemaphore(slots)
        self.limit,self.wait,self.count,self.lock=slots+waiting,wait,0,threading.Lock()
    def __enter__(self):
        with self.lock:
            if self.count>=self.limit:raise Busy()
            self.count+=1
        if self.slots.acquire(timeout=self.wait):return self
        with self.lock:self.count-=1
        raise Busy()
    def __exit__(self,*_):
        self.slots.release()
        with self.lock:self.count-=1
class Busy(Exception):pass
lock=threading.Lock()
fetch_locks=[threading.Lock() for _ in range(32)]
# Caches are keyed by the full inputs (game+UID for public showcases, a hash of
# character+gear+edit+preset+role for sims, a random token for imports) and hand out copies.
profiles=TTLCache(3600,256 if hosted else 64,True)
sims=TTLCache(6*3600,512,True)
references=TTLCache(6*3600,128,True)
sessions=TTLCache(12*3600,400,True)
images=TTLCache(24*3600,600)
# One queue per game, so a long Genshin sim never holds up Star Rail. BUILDVERSE_SIM_SLOTS sets
# the runs per game; Cloud Run uses 1 with GOMAXPROCS=1 to keep CPU low enough to keep serving pages.
slots=int(os.environ.get('BUILDVERSE_SIM_SLOTS','2'))
engine_slots={game:EngineQueue(slots,3,180) if hosted else EngineQueue(2,10**6,None) for game in ('gi','hsr')}
def reference_cache(name,element,base,lines,party,compute):
    # The exact input strings include weapon, level, talents, constellation,
    # every teammate and action, set bonuses and the seed-independent preset.
    encoded=json.dumps([simcache.salt(),'gi-reference-v1',name,element,base,lines,party],
                       separators=(',',':')).encode()
    key=hashlib.sha256(encoded).hexdigest()
    hit=references.get(key)
    if hit is not None:return hit
    hit=simcache.get(key)
    if hit is None:
        hit=compute()
        simcache.put(key,hit)
    references.put(key,hit)
    return hit

def simulate(game,packed,choice,role='dps'):
    c,raw,edit=json.loads(packed)
    # Memory first, then the hosted Cloud Storage cache (off locally), then the engines.
    key=simcache.key(game,c,raw,edit,choice,role)
    hit=sims.get(key)
    if hit is not None:return hit
    hit=simcache.get(key)
    if hit is not None:
        sims.put(key,hit)
        return sims.get(key) or hit
    try:
        with engine_slots[game]:
            # Another request may have completed this build while we queued.
            hit=sims.get(key)
            if hit is not None:return hit
            try:
                out=combat.starrail(raw,choice,edit,role) if game=='hsr' else combat.gi(c,raw,choice,edit,reference_cache)
            except combat.Unsupported as e:out=dict(error=str(e))
            except subprocess.TimeoutExpired:return dict(error="Simulation timed out. Try another rotation.")
            if 'error' not in out:sims.put(key,out)
    except Busy:return dict(error='The simulator is busy right now. Try again in a minute.')
    if 'error' not in out:simcache.put(key,out)
    return sims.get(key) or out
def saved(game,uid):
    return cache/f'{game}-{uid}.json'
def read_account(game,uid):
    if hosted:return None
    file=saved(game,uid)
    if not file.is_file():return None
    result=json.loads(file.read_text())
    if game=='gi':
        for i,c in enumerate(result['chars']):
            if c.get('origin')=='File':continue
            cid=c['id'];raw=result['_source'][cid]
            fresh=genshin({'avatarInfoList':[raw]})['chars'][0]
            fresh.update(origin='UID',seen=c.get('seen'),member=accounts.describe(game,fresh,raw))
            result['chars'][i]=fresh
            result['_members'][cid]=fresh['member']
    return result
def public(p):
    return {k:v for k,v in p.items() if not k.startswith('_')}
def store(game,uid,result,file=False):
    old=read_account(game,uid)
    result.update(game=game,uid=uid,fetched=int(time.time()))
    if not result['chars']:return result
    result['_members']={}
    for c in result['chars']:
        cid=c['id']
        result['_members'][cid]=accounts.describe(game,c,result['_source'][cid])
        c['member']=result['_members'][cid]
        c['origin']='File' if file else 'UID'
        c['seen']=result['fetched']
    if hosted:return result
    if old:
        for c in old['chars']:
            cid=c['id']
            if cid not in result['_source']:
                result['chars'].append(c)
                for k in ('_source','_members'):result[k][cid]=old[k][cid]
    path=saved(game,uid)
    fd,tmp=tempfile.mkstemp(dir=cache,prefix=path.stem+'-',suffix='.tmp')
    with os.fdopen(fd,'w') as out:out.write(json.dumps(result,allow_nan=False))
    os.replace(tmp,path)
    return result
def simulation(game,uid,cid,choice,edit=None,role='dps',session=None):
    if hosted and session:
        p=sessions.get(session)
        if not p or p['game']!=game or p['uid']!=uid:return dict(expired=True,error='This imported roster expired on the server. Import the file again.')
    else:p=read_account(game,uid) or profile(game,uid)
    c=next((x for x in p['chars'] if x['id']==cid),None)
    if not c:return dict(error='Character no longer in showcase. Refresh your UID.')
    raw=p['_source'][cid]
    edit=accounts.validate(game,edit,cid,p)
    return dict(sim=simulate(game,json.dumps([c,raw,edit]),choice,role),character=c,members=p['_members'])

def profile(game,uid):
    key=game+uid
    hit=profiles.get(key)
    if hit:return hit
    with fetch_locks[hash(key)%len(fetch_locks)]:
        hit=profiles.get(key)
        if hit:return hit
        if game=='hsr':
            raw=json.loads(fetch('https://api.mihomo.me/sr_info_parsed/'+uid+'?lang=en'))
            result=hsr(raw)
        else:
            raw=json.loads(fetch('https://enka.network/api/uid/'+uid+'/'))
            result=genshin(raw)
        if game=='hsr':result['_source']={str(x['id']):x for x in raw['characters']}
        else:result['_source']={str(x['avatarId']):x for x in raw.get('avatarInfoList',[])}
        with lock:result=store(game,uid,result)
        profiles.put(key,result,max(300 if hosted else 60,raw.get('ttl') or 0))
        return profiles.get(key) or result
def asset(path):
    if hosted and (hit:=images.get(path)):return hit
    file=cache/path.replace('/','-')
    if not hosted and file.exists():return file.read_bytes()
    url=('https://enka.network/ui/'+path+'.png' if path.startswith('UI_') else 'https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/'+path)
    data=fetch(url)
    if not data.startswith(b'\x89PNG'):raise ValueError()
    if hosted:images.put(path,data)
    else:file.write_bytes(data)
    return data
def client_ip(handler):
    # The front-end proxy appends the address it saw; take the last public hop so a client
    # can't pick its own rate-limit bucket by sending a fake X-Forwarded-For.
    if hosted:
        for hop in reversed(handler.headers.get('X-Forwarded-For','').split(',')):
            try:ip=ipaddress.ip_address(hop.strip())
            except ValueError:continue
            # One bucket per IPv6 /56, so a rotating address pool shares a limit.
            if ip.is_global:return str(ipaddress.ip_network(f'{ip}/56',strict=False)) if ip.version==6 else str(ip)
    return handler.client_address[0]
class Limiter:
    rules=dict(page=(300,60),image=(900,60),lookup=(20,60),sim=(30,60),load=(8,300))
    def __init__(self):
        self.buckets,self.lock=OrderedDict(),threading.Lock()
    def allow(self,ip,kind):
        if not hosted:return True
        count,per=self.rules[kind]
        now=time.time()
        with self.lock:
            tokens,seen=self.buckets.pop((ip,kind),(count,now))
            tokens=min(count,tokens+(now-seen)*count/per)
            ok=tokens>=1
            self.buckets[(ip,kind)]=(tokens-1 if ok else tokens,now)
            while len(self.buckets)>20000:self.buckets.popitem(last=False)
            return ok
limiter=Limiter()
origins={'http://127.0.0.1:8765','http://localhost:8765'} if not hosted else set(filter(None,os.environ.get('BUILDVERSE_ORIGINS','').split(',')))
static={}
def static_file(path):
    if hosted and path in static:return static[path]
    if path=='/catalog':
        body=json.dumps(dict(**accounts.catalogs,grades=benchmark.grades,hsrWeights=json.loads((root/"hsr-weights.json").read_text()),hsrMains=json.loads((root/"hsr-mains.json").read_text()),hosted=hosted)).encode()
        kind='application/json'
    else:
        name=path if path!='/' else '/index.html'
        kind={'html':'text/html','js':'text/javascript','css':'text/css'}[name.split('.')[-1]]+'; charset=utf-8'
        body=(root/'public'/name[1:]).read_bytes()
    entry=(body,gzip.compress(body,9),kind,'"'+hashlib.sha256(body).hexdigest()[:20]+'"')
    if hosted:static[path]=entry
    return entry
csp="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; connect-src 'self' https:; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"
class Handler(BaseHTTPRequestHandler):
    server_version='BuildVerse'
    sys_version=''
    timeout=30
    error_content_type='application/json'
    error_message_format='{"error":"%(message)s"}'
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','strict-origin-when-cross-origin')
        self.send_header('Content-Security-Policy',csp)
        self.send_header('Cross-Origin-Opener-Policy','same-origin')
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        if hosted:self.send_header('Strict-Transport-Security','max-age=31536000')
        super().end_headers()
    def limited(self,kind):
        if limiter.allow(client_ip(self),kind):return False
        body=b'{"error":"Too many requests. Wait a minute and try again."}'
        self.send_response(429)
        self.send_header('Retry-After','60')
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)
        return True
    def reply(self,body,kind,cache_control='no-store',status=200,packed=None,etag=None):
        if etag and self.headers.get('If-None-Match')==etag:
            self.send_response(304)
            self.send_header('ETag',etag)
            self.send_header('Cache-Control',cache_control)
            return self.end_headers()
        text=kind.startswith(('text/','application/json'))
        if text and 'gzip' in self.headers.get('Accept-Encoding','') and len(body)>1024:
            body=packed or gzip.compress(body,6)
            encoded=True
        else:encoded=False
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control',cache_control)
        if text:self.send_header('Vary','Accept-Encoding')
        if encoded:self.send_header('Content-Encoding','gzip')
        if etag:self.send_header('ETag',etag)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        try:
            host=self.headers.get('Host','')
            if self.headers.get('Origin') not in origins|{None}|({'https://'+host} if hosted else set()) or self.headers.get('Content-Type')!='application/json':
                return self.send_error(403)
            m=re.fullmatch(r'/(simulate|import|forget)/(hsr|gi)/([0-9]{9,10})',self.path)
            if not m:return self.send_error(404)
            action,game,uid=m.groups()
            if self.limited('load' if action=='import' else 'sim'):return
            try:size=int(self.headers.get('Content-Length',''))
            except ValueError:return self.send_error(411)
            cap=32*1024*1024 if not hosted else 16*1024*1024 if action=='import' else 256*1024
            if not 0<size<=cap:return self.send_error(413)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError('Invalid request.')
            if action=='simulate':
                choice=data.get('choice','')
                if not re.fullmatch('[a-zA-Z0-9_-]{0,100}',choice):raise ValueError('Invalid preset.')
                role=data.get('role','dps')
                if role not in ('dps','buffer','heal','shield') or (game=='gi' and role!='dps'):raise ValueError('Invalid role.')
                cid,session=data.get('cid'),data.get('session')
                if not isinstance(cid,str) or not re.fullmatch('[0-9A-Za-z_-]{1,20}',cid):raise ValueError('Invalid character.')
                if session is not None and not (isinstance(session,str) and re.fullmatch('[A-Za-z0-9_-]{20,64}',session)):raise ValueError('Invalid session.')
                out=simulation(game,uid,cid,choice,data.get('edit'),role,session)
            elif hosted and action=='forget':out={}
            elif hosted:
                rows=list((accounts.save_hsr if game=='hsr' else accounts.save_gi)(data))
                if not rows:raise ValueError('No supported characters found. Check game and file format.')
                result=store(game,uid,dict(name='Imported roster',chars=[c for c,_ in rows],_source={c['id']:r for c,r in rows}),True)
                token=secrets.token_urlsafe(24)   # per-browser handle; the roster lives only in memory
                sessions.put(token,result)
                out=public(result)
                out.update(session=token,report={'loaded':len(rows),'total':len(data.get('characters') or [])})
            else:
                with lock:
                    profiles.pop(game+uid,None)
                    if action=='forget':
                        saved(game,uid).unlink(missing_ok=True)
                        sims.clear()
                        out={}
                    else:
                        rows=list((accounts.save_hsr if game=='hsr' else accounts.save_gi)(data))
                        if not rows:raise ValueError('No supported characters found. Check game and file format.')
                        old=read_account(game,uid)
                        result=dict(name=old['name'] if old else 'Local roster',chars=[c for c,_ in rows],_source={c['id']:r for c,r in rows})
                        out=public(store(game,uid,result,True))
                        out['report']={'loaded':len(rows),'total':len(data['characters'])}
            body=json.dumps(out,allow_nan=False).encode()
        except Exception as e:
            print(repr(e),flush=True)
            msg=str(e) if isinstance(e,(ValueError,combat.Unsupported)) else 'Could not process this build. Check the file, character and equipment.'
            body=json.dumps(dict(error=msg[:200])).encode()
        self.reply(body,'application/json')
    def do_GET(self):
        path=urlsplit(self.path).path
        kind='application/json'
        status=200
        try:
            if path in ['/','/editor.js','/app.js','/style.css','/score.js','/combat.js','/catalog']:
                if self.limited('page'):return
                body,packed,kind,etag=static_file(path)
                return self.reply(body,kind,'no-cache',packed=packed,etag=etag)
            if self.limited('image' if path.startswith(('/game/','/img/')) else 'lookup'):return
            if m:=re.fullmatch('/saved/(gi|hsr)/([0-9]{9,10})',path):
                body=json.dumps(public(read_account(*m.groups()) or {})).encode()
            elif m:=re.fullmatch('/api/(hsr|gi)/([0-9]{9,10})',path):
                body=json.dumps(public(profile(*m.groups()))).encode()
            elif not hosted and (m:=re.fullmatch('/sim/(gi|hsr)/([0-9]{9,10})/([0-9b]{1,15})/([a-zA-Z0-9_-]{0,100})',path)):
                body=json.dumps(simulation(*m.groups()),allow_nan=False).encode()
            elif re.fullmatch('/game/(?:icon|image)/[A-Za-z0-9_]+/[A-Za-z0-9_]+[.]webp',path):
                kind='image/webp'
                body=(root/'engines/fribbels/public/assets'/path[6:]).read_bytes()
            elif re.fullmatch('/img/(UI_[A-Za-z0-9_]+|(?:icon|image)/[A-Za-z0-9_/]+[.]png)',path):
                local=root/'engines/fribbels/public/assets'/path[5:].replace('icon/character/','icon/avatar/').replace('.png','.webp')
                if local.is_file():
                    kind='image/webp'
                    body=local.read_bytes()
                else:
                    kind='image/png'
                    body=asset(path[5:])
            else:return self.send_error(404)
        except Exception as e:
            print(repr(e),flush=True)
            status=502;body=b'{}';kind='application/json'
        self.reply(body,kind,'public,max-age=604800' if kind.startswith('image/') and status==200 else 'no-store',status)
class Server(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=128   # the default backlog of 5 resets bursts of parallel requests
if __name__=='__main__':
    host=os.environ.get('HOST','0.0.0.0' if hosted else '127.0.0.1')
    port=int(os.environ.get('PORT','7860' if hosted else '8765'))
    server=Server((host,port),Handler)
    print(f'BuildVerse listening on {host}:{port}'+(' (hosted mode)' if hosted else ''),flush=True)
    if '--open' in sys.argv:webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()

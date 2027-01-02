import leaderboards
import farming
import json, re, time, subprocess, threading, webbrowser, sys
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from collections import Counter
from functools import lru_cache
import combat, accounts, benchmark

root=Path(__file__).resolve().parent
cache=root/'.cache'
cache.mkdir(exist_ok=True)
names=json.loads((root/'names.json').read_text())
items=json.loads((root/'items.json').read_text())
chars=json.loads((root/'characters.json').read_text())
labels=dict(hp='HP',atk='ATK',defense='DEF',spd='SPD',crit_rate='CRIT Rate',crit_dmg='CRIT DMG',effect_hit='Effect Hit Rate',effect_res='Effect RES',break_dmg='Break Effect')
labels['def']=labels.pop('defense')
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
        def aff(s):
            k=s['field']
            name=labels.get(k,s['name'].replace(' Boost',''))
            if k in ('hp','atk','def') and s['percent']: name+='%'
            return [name,s['display'],s.get('count',0),s['value']*(100 if s['percent'] else 1)]
        gear={}
        for r in c['relics']:
            gear[r['type']-1]=[r['icon'],r['level'],r['set_name'],aff(r['main_affix']),list(map(aff,r['sub_affix'])),r['rarity']]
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
                return [props.get(k,code),str(v)+('' if k in (2,5,8,24) else '%'),counts[k],v,
                        sum(combat.rolls.get(str(i),(6+i%10)/10) for i in r.get('appendPropIdList',[]) if i//10%100==k)
                        if f['rankLevel']==5 and counts[k] else None]
            slot='BRACER NECKLACE SHOES RING DRESS'.split().index(f['equipType'][6:])
            gear[slot]=[f['icon'],r['level']-1,items['sets'].get(str(f.get('setId'))) or names.get(str(f.get('setNameTextMapHash')),'Artifact'),aff(f['reliquaryMainstat']),list(map(aff,f.get('reliquarySubstats',[]))),f['rankLevel']]
        out.append(dict(name=name,id=cid,icon=icon,art=icon.replace('UI_AvatarIcon','UI_Gacha_AvatarImg'),element=props[el].split()[0],stars=4 if info.get('QualityType')=='QUALITY_PURPLE' else 5,lv=c['propMap']['4001']['ival'],rank='C'+str(len(c.get('talentIdList',[]))),stats=stats,gear=gear,weapon=weapon))
    return dict(name=data.get('playerInfo',{}).get('nickname','Traveler'),chars=out)
def fetch(url):
    return subprocess.check_output(['curl','-fsS','--max-time','20','-A','BuildVerse/1.0 (local showcase)',url])
lock=threading.Lock()
profiles={}
engine_slots=threading.Semaphore(2)
@lru_cache(maxsize=128)
def simulate(game,packed,choice,role='dps'):
    c,raw,edit=json.loads(packed)
    with engine_slots:
        try:
            return combat.starrail(raw,choice,edit,role) if game=='hsr' else combat.gi(c,raw,choice,edit)
        except combat.Unsupported as e:return dict(error=str(e))
        except subprocess.TimeoutExpired:return dict(error="Simulation timed out. Try another rotation.")
def saved(game,uid):
    return cache/f'{game}-{uid}.json'
def read_account(game,uid):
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
    if old:
        for c in old['chars']:
            cid=c['id']
            if cid not in result['_source']:
                result['chars'].append(c)
                for k in ('_source','_members'):result[k][cid]=old[k][cid]
    path=saved(game,uid)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,allow_nan=False))
    tmp.chmod(0o600)
    tmp.replace(path)
    return result
def simulation(game,uid,cid,choice,edit=None,role='dps'):
    p=read_account(game,uid) or profile(game,uid)
    c=next((x for x in p['chars'] if x['id']==cid),None)
    if not c:return dict(error='Character no longer in showcase. Refresh your UID.')
    raw=p['_source'][cid]
    edit=accounts.validate(game,edit,cid,p)
    return dict(sim=simulate(game,json.dumps([c,raw,edit]),choice,role),character=c,members=p['_members'])

def profile(game,uid):
    key=game+uid
    with lock:
        if key in profiles and profiles[key][0]>time.time():return profiles[key][1]
        if game=='hsr':
            raw=json.loads(fetch('https://api.mihomo.me/sr_info_parsed/'+uid+'?lang=en'))
            result=hsr(raw)
        else:
            raw=json.loads(fetch('https://enka.network/api/uid/'+uid+'/'))
            result=genshin(raw)
        if game=='hsr':result['_source']={str(x['id']):x for x in raw['characters']}
        else:result['_source']={str(x['avatarId']):x for x in raw.get('avatarInfoList',[])}
        result=store(game,uid,result)
        profiles[key]=(time.time()+max(60,raw.get('ttl') or 0),result)
        return result
def asset(path):
    file=cache/path.replace('/','-')
    if file.exists():return file.read_bytes()
    url=('https://enka.network/ui/'+path+'.png' if path.startswith('UI_') else 'https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/'+path)
    data=fetch(url)
    if not data.startswith(b'\x89PNG'):raise ValueError()
    file.write_bytes(data)
    return data
class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            if self.headers.get('Origin') not in ('http://127.0.0.1:8765','http://localhost:8765',None) or self.headers.get('Content-Type')!='application/json':
                return self.send_error(403)
            size=int(self.headers['Content-Length'])
            if not 0<size<=32*1024*1024:return self.send_error(413)
            data=json.loads(self.rfile.read(size))
            m=re.fullmatch(r'/(simulate|import|forget|farm|boards)/(hsr|gi)/([0-9]{9,10})',self.path)
            if not m:return self.send_error(404)
            action,game,uid=m.groups()
            if action=='boards':
                p=read_account(game,uid)
                c=next((x for x in (p or {}).get('chars',[]) if x['id']==data['cid'] and x.get('origin')=='UID'),None)
                if not c:raise ValueError('Import a public UID build first.')
                unit=c['member']['unit'] if game=='hsr' else c['id']
                out=leaderboards.lookup(game,uid,unit,accounts.catalogs['hsr']['units'],data.get('payload'))
            elif action=='farm':
                data0=simulation(game,uid,data['cid'],'')
                if 'error' in data0:raise ValueError(data0['error'])
                c=data0['character']
                s=data0['sim']
                weights=s.get('autoWeights') if game=='gi' else json.loads((root/'hsr-weights.json').read_text()).get(c['member']['unit'])
                if not weights or not any(weights.values()):raise ValueError(s.get('error') or 'Auto weights unavailable for this build.')
                normalized=dict(c,gear={str(k):v for k,v in c['gear'].items()})
                out=dict(farm=farming.report(game,normalized,weights,data.get("targetDrops")),character=c,
                         score=s.get('score'),choice=s.get('choice'),reason=s.get('unranked') or s.get('error'),
                         warnings=s.get('warnings',[]))
            elif action=='simulate':
                choice=data.get('choice','')
                if not re.fullmatch('[a-zA-Z0-9_-]{0,100}',choice):raise ValueError('Invalid preset.')
                role=data.get('role','dps')
                if role not in ('dps','buffer','heal','shield') or (game=='gi' and role!='dps'):raise ValueError('Invalid role.')
                out=simulation(game,uid,data['cid'],choice,data.get('edit'),role)
            else:
                with lock:
                    profiles.pop(game+uid,None)
                    if action=='forget':
                        saved(game,uid).unlink(missing_ok=True)
                        leaderboards.forget(game,uid)
                        simulate.cache_clear()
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
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        path=urlsplit(self.path).path
        kind='application/json'
        status=200
        try:
            if m:=re.fullmatch('/saved/(gi|hsr)/([0-9]{9,10})',path):
                body=json.dumps(public(read_account(*m.groups()) or {})).encode()
            elif path=='/catalog':
                body=json.dumps(dict(**accounts.catalogs,grades=benchmark.grades,hsrWeights=json.loads((root/"hsr-weights.json").read_text()),hsrMains=json.loads((root/"hsr-mains.json").read_text()))).encode()
            elif path in ['/','/editor.js','/rarity.js','/boards.js','/glass.css','/app.js','/style.css','/score.js','/combat.js']:
                path=path if path!='/' else '/index.html'
                kind={'html':'text/html','js':'text/javascript','css':'text/css'}[path.split('.')[-1]]+'; charset=utf-8'
                body=(root/'public'/path[1:]).read_bytes()
            elif m:=re.fullmatch('/api/(hsr|gi)/([0-9]{9,10})',path):
                body=json.dumps(public(profile(*m.groups()))).encode()
            elif m:=re.fullmatch('/sim/(gi|hsr)/([0-9]{9,10})/([0-9b]{1,15})/([a-zA-Z0-9_-]{0,100})',path):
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
            status=502;body=b'{}'
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','public,max-age=86400' if kind=='image/png' else 'no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    if '--open' in sys.argv:webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()

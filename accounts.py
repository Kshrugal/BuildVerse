"""Convert equipped builds only. Never persist credentials or unrecognized JSON fields."""
import json,re,math
import combat as sim
from collections import defaultdict
from pathlib import Path
root=Path(__file__).parent
db=json.loads((sim.eng/'fribbels/src/data/game_data.json').read_text())
def norm(k):return re.sub('[^a-z0-9]','',str(k).lower())
names=json.loads((root/'names.json').read_text())
lookup={norm(v):v for v in names.values()}
art_main=sim.art_main
hs={'units':{},'weapons':{}}
gs={'units':{},'weapons':{}}
for table,out,folder in [('characters','units','avatar'),('lightCones','weapons','light_cone')]:
    for k,x in db[table].items():
        if x.get('unreleased'):continue
        hs[out][k]=dict(name=x['name']+(' · Enhanced' if 'b' in k else ''),kind=x['path'],icon=f'/game/icon/{folder}/{k}.webp')
for table,items,field in [('units',sim.roster,'icon_name'),('weapons',sim.catalog('weapon'),'image_name')]:
    for k,x in items.items():
        gs[table][k]=dict(name=lookup.get(k,k.capitalize()),kind=x['weapon_class'],icon='/img/'+x[field].replace('_Awaken',''))
catalogs={'hsr':hs,'gi':gs}
def bounded(x,a,b):
    n=int(x)
    if not a<=n<=b:raise ValueError('Value outside game limits')
    return n
def validate(game,edit,cid,profile):
    if not edit:return None
    cat=catalogs[game]
    lead_only=game=='gi' and 'lead' in edit
    rows=[edit['lead']] if lead_only else edit['members']
    if not lead_only and (len(rows)!=4 or len({r['unit'].split('b1')[0] for r in rows})!=4):raise ValueError('Choose four distinct characters.')
    if rows[0]['unit']!=profile['_members'][cid]['unit']:raise ValueError('Wrong lead character.')
    safe=[]
    for i,r in enumerate(rows):
        u,w=r['unit'],r['weapon']
        if cat['units'][u]['kind']!=cat['weapons'][w]['kind']:raise ValueError('Choose compatible equipment.')
        item=dict(unit=u,weapon=w,rank=bounded(r['rank'],0,6),refine=bounded(r['refine'],1,5),level=bounded(r.get('level',90),1,90))
        if game=='gi' and i and r.get('owned'):
            source=next((c for c in profile['chars'] if profile['_members'][c['id']]['unit']==u),None)
            if not source:raise ValueError('Refresh the account to use this build.')
            _,base,gear=sim.gi_build(source,profile['_source'][source['id']])
            item['source']=base+gear
        safe.append(item)
    if lead_only:return dict(lead=safe[0])
    actions=edit.get('actions','').strip()
    if len(actions)>500 or not re.fullmatch('[a-z0-9_ ,:;\\n]*',actions):raise ValueError('Invalid action list.')
    return dict(members=safe,actions=actions)
def describe(game,c,raw):
    if game=='hsr':
        u=str(raw['id'])
        if raw.get('enhanced') and 'b' not in u:u+='b1'
        w=str((raw.get('light_cone') or {}).get('id',''))
        talents=[x['level'] for x in raw.get('skills',[])[:4]]
    else:
        u=sim.units.get((int(c['id']),raw['skillDepotId']),'')
        w=next((sim.weapons.get(e['itemId'],'') for e in raw['equipList'] if 'weapon' in e),'')
        talents=[raw.get('skillLevelMap',{}).get(str(sim.roster.get(u,{}).get('skill_details',{}).get(k)),0) for k in ['attack','skill','burst']]
    return dict(unit=u,weapon=w,rank=int(c['rank'][1:]),refine=int(c['weapon'][2][1:]) if c['weapon'] else 1,level=c['weapon'][3] if c['weapon'] else 90,talents=talents)
def entry(game,unit,uid,level,rank,weapon,gear,stats):
    info=catalogs[game]['units'][unit]
    if game=='hsr':
        meta=db['characters'][unit]
        return dict(id=uid,name=info['name'],lv=level,rank='E'+str(rank),icon=f'icon/character/{unit}.png',art=f'image/character_portrait/{unit}.png',element=meta['element'],stars=meta['rarity'],stats=stats,gear=gear,weapon=weapon)
    meta=sim.roster[unit]
    icon=meta['icon_name']
    return dict(id=uid,name=info['name'],lv=level,rank='C'+str(rank),icon=icon,art=icon.replace('UI_AvatarIcon','UI_Gacha_AvatarImg'),element=meta['element'],stars=4 if 'PURPLE' in meta['rarity'] else 5,stats=stats,gear=gear,weapon=weapon)
def stat(k,v):
    v=float(v)
    if not math.isfinite(v) or v<0 or v>10000:raise ValueError('Invalid equipment stat.')
    return [k,str(round(v,1)).removesuffix('.0')+('' if k in ['HP','DEF','ATK','SPD','Elemental Mastery'] else '%'),0,v]
def save_hsr(data):
    relics={str(r.get('id')):r for r in data['relics']}
    sets={r['name']:r['id'] for r in db['relics']}
    slots=['Head','Hands','Body','Feet','PlanarSphere','LinkRope']
    for x in data['characters']:
        f=x['form'];u=str(f['characterId']);w=str(f.get('lightCone') or '')
        if u not in hs['units']:continue
        rank=bounded(f.get('characterEidolon',0),0,6)
        gear={};saved=[]
        for rid in x.get('equipped',{}).values():
            r=relics.get(str(rid))
            if not r or r['set'] not in sets:continue
            i=slots.index(r['part'])
            def clean(s):
                k,v=stat(str(s['stat'])[:40],s['value'])[::3]
                return dict(stat=k,value=v)
            item=dict(part=r['part'],set=r['set'],grade=bounded(r['grade'],2,5),enhance=bounded(r['enhance'],0,15),main=clean(r['main']),substats=list(map(clean,r['substats'][:4])))
            saved.append(item)
            def show(s):return stat(s['stat'].replace(' Boost',''),s['value'])
            gear[i]=[f"icon/relic/{sets[r['set']]}_{i%4}.png",item['enhance'],r['set'],show(item['main']),list(map(show,item['substats'])),item['grade']]
        weapon=cone=None
        if w in hs['weapons']:
            s=bounded(f.get('lightConeSuperimposition') or 1,1,5)
            cone=dict(id=w,rank=s)
            weapon=[f'image/light_cone_portrait/{w}.png',hs['weapons'][w]['name'],'S'+str(s),bounded(f.get('lightConeLevel') or 80,1,80)]
        c=entry('hsr',u,u,bounded(f.get('characterLevel') or 80,1,80),rank,weapon,gear,[])
        yield c,dict(id=u,rank=rank,light_cone=cone,saved=saved,relics=saved)
def save_gi(data):
    if data.get('format')!='GOOD':raise ValueError('Choose a GOOD export.')
    arms={x['location']:x for x in data['weapons'] if x.get('location')}
    artifacts=defaultdict(list)
    for x in data['artifacts']:
        if x.get('location'):artifacts[x['location']].append(x)
    labels=dict(zip('hp atk def hp_ atk_ def_ critRate_ critDMG_ eleMas enerRech_ heal_'.split(),['HP','ATK','DEF','HP%','ATK%','DEF%','CRIT Rate','CRIT DMG','Elemental Mastery','Energy Recharge','Healing Bonus']))
    slots=['flower','plume','sands','goblet','circlet']
    for x in data['characters']:
        loc=x['key'];u=norm(loc)
        if u not in sim.roster:continue
        meta=sim.roster[u];uid=str(meta['id'])
        rank=bounded(x.get('constellation',0),0,6)
        talents=[bounded(x['talent'][k],1,10) for k in ('auto','skill','burst')]
        raw=dict(skillDepotId=meta['sub_id'],skillLevelMap={str(meta['skill_details'][k]):v for k,v in zip(['attack','skill','burst'],talents)},propMap={'1002':{'ival':bounded(x['ascension'],0,6)}},equipList=[])
        gear={};weapon=None
        if loc in arms:
            a=arms[loc];w=norm(a['key'])
            if w in gs['weapons']:
                weapon=[gs['weapons'][w]['icon'][5:],gs['weapons'][w]['name'],'R'+str(bounded(a['refinement'],1,5)),bounded(a['level'],1,90)]
                raw['equipList'].append(dict(itemId=weapon_ids[w],weapon=dict(promoteLevel=bounded(a['ascension'],0,6))))
        for a in artifacts[loc]:
            i=slots.index(a['slotKey']);rarity=bounded(a['rarity'],1,5);lv=bounded(a['level'],0,20)
            sid=set_ids.get(norm(a['setKey']))
            if not sid:continue
            icon=f'UI_RelicIcon_{sid}_{[4,2,5,1,3][i]}'
            k=a['mainStatKey'];v=art_main[str(rarity)][k][lv]
            main=stat(labels.get(k,k.split('_')[0].title()+' DMG'),v*100 if k.endswith('_') else v)
            subs=[stat(labels[y['key']],y['value']) for y in a['substats'] if y.get('key')]
            gear[i]=[icon,lv,names.get(str(artifact_meta[norm(a['setKey'])]['text_map_id']),norm(a['setKey'])),main,subs,rarity]
            raw['equipList'].append(dict(flat=dict(setId=sid,icon=icon),reliquary={}))
        yield entry('gi',u,uid,bounded(x['level'],1,100),rank,weapon,gear,[['Base talents',' / '.join(map(str,talents))]]),raw
weapon_ids={v:k for k,v in sim.weapons.items()}
artifact_meta=sim.catalog('artifact')
set_ids={v:k for k,v in sim.sets.items()}

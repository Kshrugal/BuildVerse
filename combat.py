import json, re, subprocess, tempfile, shutil, math, functools, benchmark
from pathlib import Path
from collections import Counter, defaultdict

root=Path(__file__).resolve().parent
eng=root/'engines'
rolls=json.loads((root/'affixes.json').read_text())
limits={'HP':298.75,'HP%':5.83,'ATK':19.45,'ATK%':5.83,'DEF':23.15,'DEF%':7.29,'CRIT Rate':3.89,'CRIT DMG':7.77,'Energy Recharge':6.48,'Elemental Mastery':23.31}
def exact_rolls(sub,ids):
    # Enka publishes individual roll IDs, including upgrades. Use the rounded
    # display value as a check before replacing it with higher precision.
    stat,_,n,v,*_=sub
    code={'HP':2,'HP%':3,'ATK':5,'ATK%':6,'DEF':8,'DEF%':9,'CRIT Rate':20,'CRIT DMG':22,'Energy Recharge':23,'Elemental Mastery':24}.get(stat)
    seq=[str(i) for i in ids if i//10%100==code]
    if not seq or len(seq)!=n or not all(k in rolls for k in seq):return v
    exact=sum(rolls[k] for k in seq)*limits[stat]
    return exact if abs(exact-v)<=(0.501 if stat in ['HP','ATK','DEF','Elemental Mastery'] else 0.051) else v

gc=eng/'gcsource'
art_main=json.loads((gc/'ui/packages/ui/src/data/artifact_main_gen.json').read_text())
main_keys={'HP':'hp','ATK':'atk','HP%':'hp_','ATK%':'atk_','DEF%':'def_','CRIT Rate':'critRate_',
    'CRIT DMG':'critDMG_','Energy Recharge':'enerRech_','Elemental Mastery':'eleMas','Healing Bonus':'heal_'}

stat_keys={'HP':'hp','ATK':'atk','DEF':'def','HP%':'hp%','ATK%':'atk%','DEF%':'def%','CRIT Rate':'cr','CRIT DMG':'cd','Energy Recharge':'er','Elemental Mastery':'em','Healing Bonus':'heal','Physical DMG':'phys%'}

def main_delta(piece):
    # Keep the imported stat and rarity. Add only the table's level difference.
    label=piece[3][0]
    key=main_keys.get(label,label.split()[0].lower()+'_dmg_')
    table=art_main[str(piece[5])][key]
    return max(0,table[-1]-table[piece[1]])

def growth_line(name,c):
    increases=Counter()
    for piece in c['gear'].values():
        delta=main_delta(piece)
        if delta>0:
            stat=piece[3][0]
            increases[stat_keys.get(stat,stat.split()[0].lower()+'%')]+=delta
    if not increases:return ''
    return name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in increases.items())+';\n'

def catalog(kind):
    return json.loads((gc/f'ui/packages/ui/src/data/{kind}.dm.json').read_text())['data']
weapons={v['id']:k for k,v in catalog('weapon').items()}
sets={v['id']:k for k,v in catalog('artifact').items()}
units={(v['id'],v.get('sub_id',0)):k for k,v in catalog('character').items()}
roster=catalog('character')
aliases=dict(re.findall(r'"(\w+)":\s+keys\.(\w+)',(gc/'pkg/shortcut/character.dm.go').read_text()))
weapon_aliases={key:val.lower() for key,val in re.findall(r'"(\w+)":\s+keys\.(\w+)',(gc/'pkg/shortcut/weapon.dm.go').read_text())}
templates=defaultdict(list)
for file in sorted((gc/'scripts/golden/configs').glob('*.txt')):
    data=re.sub(r'#[^\n]*','',file.read_text(errors='replace')).strip()
    team=re.findall(r'(?im)^\s*(\w+)\s+char\s+',data)
    if len(team)!=4 or len(set(team))!=4:continue
    for alias in team:
        canonical=aliases.get(alias,alias).lower()
        if canonical in roster and canonical!=alias:
            data=re.sub(r'\b'+alias+r'\b',canonical,data)
    team=re.findall(r'(?im)^\s*(\w+)\s+char\s+',data)
    for i,name in enumerate(team):
        if not re.search(r'(?im)^\s*'+name+r'\s+add\s+stats\s+',data):continue
        templates[name].append((i,file.stem,team,data))
for group in templates.values():group.sort()
class Unsupported(Exception):pass
def run_gc(text,name,batch=0):
    # Each run gets its own private directory, so parallel sims never share files.
    tmp=tempfile.mkdtemp(prefix='buildverse-gc-')
    try:
        config=Path(tmp)/'rotation.txt'
        output=Path(tmp)/'out.json'
        config.write_text(text)
        p=subprocess.run([eng/'seeded','-batch',str(batch),'-c',config,'-out',output],capture_output=True,timeout=14)
        if p.returncode or not output.exists():
            raise Unsupported('gcsim rejected the rotation. '+(p.stdout+p.stderr).decode(errors='replace')[:160])
        d=json.loads(output.read_bytes())
    finally:shutil.rmtree(tmp,ignore_errors=True)
    s=d['statistics']
    i=next(i for i,c in enumerate(d['character_details']) if c['name']==name)
    stats=s['character_dps'][i]
    if stats['mean']<=0:raise Unsupported('No personal damage in this rotation.')
    timing=[]
    for j,unit in enumerate(d['character_details']):
        actions=s['character_actions'][j].get('sources',{})
        waits={k:v['mean'] for k,v in s['failed_actions'][j].items() if v['mean']>0}
        timing.append(dict(dps=s['character_dps'][j]['mean'],unit=unit['name'],field=s['field_time'][j]['mean'],waits=waits,
                           bursts=actions.get('burst',{}).get('mean',0),skills=actions.get('skill',{}).get('mean',0)))
    party={k:dict(mean=s[k]['mean'],sd=s[k]['sd']) for k in ('dps','hps','shp')}
    return dict(party=party,timing=timing,lead=name,damage=stats['mean'],teamDamage=s['dps']['mean'],sd=stats['sd'],n=s['iterations'],duration=s['duration']['mean'],
        sources={k:v['mean'] for k,v in s['source_dps'][i]['sources'].items()},warnings=s.get('warnings'),config=text,
        members=[dict(unit=x['name'],rank=x.get('cons',0),weapon=x['weapon']['name'],refine=x['weapon'].get('refine',1),level=x['weapon']['level']) for x in d['character_details']],
        build=d['character_details'][i],version=d['sim_version'] or 'f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451')
def gi_build(c,raw):
    cid=int(c['id'])
    name=units.get((cid,raw['skillDepotId']),units.get((cid,0)))
    if not name:raise Unsupported('This character is not in the installed gcsim catalog.')
    if not c['weapon'] or not c['gear']:raise Unsupported('Equip artifacts and a weapon to simulate.')
    equip=raw['equipList']
    weapon=next(e for e in equip if 'weapon' in e)
    wid=weapons.get(weapon['itemId'])
    if not wid:raise Unsupported('Weapon unavailable in gcsim.')
    cap=[20,40,50,60,70,80,90]
    level=int(c['lv'])
    if level>100:raise Unsupported('This build exceeds the supported level cap.')
    asc=level if level>90 else cap[int(raw['propMap']['1002']['ival'])]
    wmax=cap[weapon['weapon'].get('promoteLevel',0)]
    _,_,rank,wl=c['weapon']
    if None in [e['flat'].get('setId') for e in equip if 'reliquary' in e]:raise Unsupported('Missing artifact set information.')
    meta=json.loads((root/'characters.json').read_text())
    order=meta.get(str(cid)+'-'+str(raw['skillDepotId']),meta.get(str(cid),{})).get('SkillOrder',[])
    if len(order)<3 or not all(str(i) in raw.get('skillLevelMap',{}) for i in order[:3]):raise Unsupported('Talent data unavailable.')
    talents=','.join(str(raw['skillLevelMap'][str(i)]) for i in order[:3])
    base=f"{name} char lvl={level}/{asc} cons={c['rank'][1:]} talent={talents};\n{name} add weapon=\"{wid}\" refine={rank[1:]} lvl={wl}/{wmax};\n"
    pieces=Counter(e['flat'].get('setId') for e in equip if 'reliquary' in e)
    gear=''
    bonus=Counter()
    for sid,n in pieces.items():
        if n<2:continue
        if sid in (10010,10011) and n<4:
            bonus['hp' if sid==10010 else 'def']+=1000 if sid==10010 else 100
            continue
        if sid not in sets:raise Unsupported(f'Artifact set {sid} is imported but its bonus is unsupported in gcsim.')
        gear+=f'{name} add set="{sets[sid]}" count={n};\n'
    stats=bonus
    ids={e['flat']['icon']:e['reliquary'].get('appendPropIdList',[]) for e in equip if 'reliquary' in e}
    for r in c['gear'].values():
        for sub in [r[3],*r[4]]:
            stat=sub[0]
            v=exact_rolls(sub,ids[r[0]]) if sub[2] else sub[3]
            if sub is r[3] and stat=='Elemental Mastery' and r[5]==5 and r[1]==20:v=186.5
            k=stat_keys.get(stat,stat.split()[0].lower()+'%')
            stats[k]+=v if k in ('hp','atk','def','em') else v/100
    gear+=name+' add stats '+' '.join(f'{k}={v:.7f}' for k,v in stats.items())+';\n'
    return name,base,gear

def gi(c,raw,choice,edit=None):
    name,base,gear=gi_build(c,raw)
    edit=edit or {}
    group=templates[name]
    auto=False
    if not group:
        if not edit.get('members'):raise Unsupported('No gcsim preset for '+name+'. Pick teammates in Edit team to score with a standard rotation.')
        if not edit.get('actions'):edit,auto=dict(edit,actions=DEFAULT_ACTIONS),True
        group=[(0,'manual',[row['unit'] for row in edit['members']],base+gear)]
    def preset_cons(data,unit=name):
        m=re.search(r'(?im)^\s*'+unit+r'\s+char[^;]*?cons\s*=\s*(\d+)',data)
        return int(m[1]) if m else 0
    user_cons=edit['lead']['rank'] if 'lead' in edit else (edit['members'][0]['rank'] if edit else int(c['rank'][1:]))
    group=sorted(group,key=lambda row:(preset_cons(row[3])>user_cons,row[0]!=0,abs(preset_cons(row[3])-user_cons)))
    if edit.get('members') and not edit.get('actions'):
        units={row['unit'] for row in edit['members']}
        same=[row for row in group if set(row[2])==units]
        if same:
            # An edited team that matches another preset reuses that rotation.
            if choice not in {row[1] for row in same}:choice=same[0][1]
        else:
            # No preset was written for this team. Fall back to a generic
            # skill/burst loop so the references still share one rotation.
            edit=dict(edit,actions=DEFAULT_ACTIONS)
            auto=True
    options=[dict(id=t,team=team,cons=preset_cons(cfg),requirements={k:preset_cons(cfg,k) for k in team}) for _,t,team,cfg in group]
    def portraits(names):
        return [roster.get(k,{}).get('icon_name') for k in names]
    for index,(_,t,team,data) in enumerate(group):
        if choice and t!=choice:continue
        lines=re.findall(r'(?im)^\s*'+name+r'\s+add\s+(?:set|stats)\s*[^;]*;',data)
        if not lines:continue
        clean=re.sub(r'(?im)^\s*'+name+r'\s+(?:char|add)\s+[^;]*;','',data)
        def opts(m):
            return 'options '+re.sub(r'(?i)\b(?:iteration|workers|debug)\s*=\s*\w+','',m[1])+' iteration=1000 workers=4;'
        clean,n=re.subn(r'(?im)^\s*options\s+([^;]*);',opts,clean)
        if not n:clean='options iteration=1000 workers=4;\n'+clean
        clean=re.sub(r'\n\s*\n','\n',clean)
        try:
            preset_party=clean
            if edit:
                base,clean,team=custom_gi(name,base,clean,team,edit)
            def run(equipment,trials,batch=0):
                return run_gc(base+equipment+clean.replace('iteration=1000',f'iteration={trials}'),name,batch)
            a=run(gear,1000,1)
            if edit:
                used={x['unit']:x for x in a['members']}
                for row in ([edit['lead']] if 'lead' in edit else edit['members']):
                    if row['unit'] not in used or any(used[row['unit']][k]!=row[k] for k in ('rank','weapon','refine','level')):
                        raise Unsupported('gcsim could not apply all requested equipment. Check your team.')
            element=dict(Fire='pyro',Water='hydro',Electric='electro',Ice='cryo',Rock='geo',Wind='anemo',Grass='dendro').get(roster[name]['element'],'phys')
            bench=benchmark.evaluate(name,lines,element,run,a,gear)
            if edit.get('members') and not edit.get('actions'):
                # Keep the lead exactly as edited. Restore just the preset teammates.
                try:
                    control=run_gc(base+gear+preset_party,name,1)
                    bench['control']=dict(damage=control['damage'],teamDamage=control['teamDamage'],
                        members=control['members'],warnings=control.get('warnings'))
                except (Unsupported,subprocess.TimeoutExpired,KeyError,StopIteration):
                    pass
            growth=growth_line(name,c)
            if growth:
                # Identical seeds to isolate the effect of unfinished main stats.
                try:
                    enhanced=run(gear+growth,1000,1)
                    bench['growth']=dict(damage=enhanced['damage'],warnings=enhanced.get('warnings'))
                except (Unsupported,subprocess.TimeoutExpired):
                    pass
            # The three references run on the same team and rotation, so the
            # benchmark measures the build under whatever team is selected.
            reason=None
            notes=[]
            if auto:
                notes.append('No preset rotation for this team. A standard rotation is used for the build and all references: teammates use skill and burst when ready, and the lead attacks in between.')
            elif edit.get('actions'):
                notes.append('Custom rotation. The references use the same actions.')
            elif preset_cons(data)>a['build'].get('cons',0):
                notes.append('This rotation was written for C'+str(preset_cons(data))+'. The references use your constellation.')
            waits=[w for w in bench.get('warnings') or [] if w in WAIT_NOTES]
            if waits:
                notes.append('gcsim: '+', '.join(WAIT_NOTES[w] for w in waits)+'. This affects the build and references alike.')
            if edit.get('members') and not edit.get('actions') and any(row['rank']<preset_cons(data,row['unit']) for row in edit['members'][1:]):
                notes.append('A teammate is below the constellation this rotation was written for.')
            if len(c['gear'])<5:
                reason='Equip all five artifacts to score this build.'
            bench['notes']=notes
            if reason:bench['unranked']=reason
            benchmark.guard(bench,reason)
            return dict(actual=a,**bench,presetCons=preset_cons(data),icons=portraits(team),team=team,choice=t,options=options,customRotation='standard' if auto else 'custom' if edit.get('actions') else None)
        except (Unsupported,subprocess.TimeoutExpired,StopIteration,KeyError) as err:
            if isinstance(err,subprocess.TimeoutExpired):raise
            if edit or choice or index>=2:
                return dict(error=str(err) or 'This rotation could not be simulated.',options=options,choice=t)
    raise Unsupported('No matching simulation preset.')

DEFAULT_ACTIONS='2 skill, burst; 3 skill, burst; 4 skill, burst; 1 skill, burst, attack:4'
@functools.cache
def stances():
    """Skills and bursts that change a character's own attacks, read from the gcsim source:
    the ability adds a status that the character's attack or charge code checks.
    Maps character key -> {'skill'|'burst': status key}."""
    out={}
    source=gc/'internal/characters'
    if not source.is_dir():return out
    for d in sorted(source.iterdir()):
        cfg=d/'config.yml'
        if not cfg.is_file():continue
        name=re.search(r'(?m)^name:\s*(\w+)',cfg.read_text())
        code={f.name:f.read_text() for f in d.glob('*.go') if not f.name.endswith('_test.go')}
        consts=dict(re.findall(r'\b(\w+)\s*=\s*"([^"]+)"','\n'.join(code.values())))
        attacks=code.get('attack.go','')+code.get('charge.go','')
        for ability in ('skill','burst'):
            for key in re.findall(r'\bc\.AddStatus\((\w+),',code.get(ability+'.go','')):
                if name and key in consts and re.search(r'\b'+key+r'\b',attacks):
                    out.setdefault(name[1],{})[ability]=consts[key]
                    break
    return out
def generic_rotation(lead,mates):
    """Priority loop for teams without a preset: teammates swap in for skill and burst when
    they are ready, the lead uses its own when ready and otherwise keeps attacking, so
    nobody idles waiting for energy. A skill or burst that changes the lead's attacks is
    followed by attacks until its status ends."""
    lines=['active '+lead+';','while 1 {']
    for unit in mates:
        lines+=[f'  if .{unit}.skill.ready {{ {unit} skill; }}',f'  if .{unit}.burst.ready {{ {unit} burst; }}']
    def use(ability):
        status=stances().get(lead,{}).get(ability)
        hold=f' while .{lead}.status.{status} > 0 {{ {lead} attack; }}' if status else ''
        return f'  if .{lead}.{ability}.ready {{ {lead} {ability};{hold} }}'
    lines+=[use('skill'),use('burst'),f'  {lead} attack;','}']
    return '\n'.join(lines)+'\n'
# Cooldown waits are normal in any rotation and are not shown.
WAIT_NOTES=dict(insufficient_energy='some bursts wait for energy',insufficient_stamina='some actions wait for stamina',target_overlap='targets overlap')

def custom_gi(name,base,clean,team,edit):
    if 'lead' in edit:rows=[edit['lead']]
    else:rows=edit['members']
    def change(text,row):
        unit=row['unit']
        if not re.search(r'(?im)^\s*'+unit+r'\s+char[^;]*?cons\s*=',text):
            text=re.sub(r'(?im)(^\s*'+unit+r'\s+char)',lambda m:m[1]+' cons='+str(row['rank']),text)
        text=re.sub(r'(?im)(^\s*'+unit+r'\s+char[^;]*?cons\s*=\s*)\d+',lambda m:m[1]+str(row['rank']),text)
        level=row.get('level',90)
        cap=next(x for x in (20,40,50,60,70,80,90) if x>=level)
        prior=re.search(r'(?im)^\s*'+unit+r'\s+add\s+weapon\s*=\s*"([^"]+)"[^;]*?lvl\s*=\s*(\d+)/(\d+)',text)
        same=prior and weapon_aliases.get(prior[1],prior[1])==weapon_aliases.get(row['weapon'],row['weapon'])
        if same and int(prior[2])==level:
            cap=int(prior[3])
        # Preserve simulator-specific passive settings only on the original weapon.
        params=''
        if same:
            line=text[prior.start():text.index(';',prior.end())]
            settings=re.search(r'(?i)\+params\b.*',line)
            if settings:params=' '+settings[0]
        weapon=f'{unit} add weapon="{row["weapon"]}" refine={row["refine"]} lvl={level}/{cap}{params};'
        return re.sub(r'(?im)^\s*'+unit+r'\s+add\s+weapon[^;]*;',lambda m:weapon,text)
    base=change(base,rows[0])
    if 'lead' in edit:return base,clean,team
    teammates=[x for x in team if x!=name]
    names=[x['unit'] for x in rows]
    if edit.get('actions'):
        clean='options swap_delay=12 iteration=1000 workers=4 duration=90;\ntarget lvl=100 resist=0.1 radius=2 pos=0,2.4;\nenergy every interval=480,720 amount=1;\n'
        for row in rows[1:]:
            unit=row['unit']
            if not templates[unit] and not row.get('source'):
                raise Unsupported('Import equipped artifacts for '+unit+' before using this teammate.')
            if row.get('source'):clean+=row['source']
            else:clean+='\n'.join(re.findall(r'(?im)^\s*'+unit+r'\s+(?:char|add)\s*[^;]*;',templates[unit][0][3]))+'\n'
            clean=change(clean,row)
        if edit['actions']==DEFAULT_ACTIONS:
            return base,clean+generic_rotation(names[0],names[1:]),names
        seq=[]
        for step in edit['actions'].split(';'):
            if not step.strip():continue
            m=re.fullmatch(r'([1-4])\s+(.+)',step.strip())
            commands=[x.strip() for x in m[2].split(',')] if m else []
            if not commands or any(not re.fullmatch(r'(attack|skill|burst|dash|charge|aim|jump|high_plunge|low_plunge)(:[1-9])?',x) for x in commands):
                raise Unsupported('Use slot numbers and actions, for example “2 skill, burst; 1 attack:4”.')
            seq.append(names[int(m[1])-1]+' '+', '.join(commands)+';')
        if not seq:raise Unsupported('Enter a rotation.')
        if not any(line.startswith(name+' ') for line in seq):raise Unsupported('Include an action for the lead in slot 1.')
        clean+='active '+seq[0].split()[0]+';\nwhile 1 {\n'+'\n'.join(seq)+'\n}\n'
    else:
        if set(teammates)!=set(names[1:]):raise Unsupported('Choose a custom rotation for the new team.')
        for row in rows[1:]:
            unit=row['unit']
            if row.get('source'):
                clean=row['source']+re.sub(r'(?im)^\s*'+unit+r'\s+(?:char|add)\s*[^;]*;','',clean)
            clean=change(clean,row)
    return base,clean,names

def starrail(raw,choice,edit=None,role="dps"):
    if not raw.get('light_cone') or len(raw['relics'])!=6:
        raise Unsupported('Equip six relics and a light cone to run Fribbels.')
    if role not in ('dps','buffer','heal','shield'):raise Unsupported('Unknown scoring role.')
    form=dict(role=role,avatarId=str(raw['id'])+('b1' if raw.get('enhanced') and 'b' not in str(raw['id']) else ''),
        rank=raw['rank'],equipment=dict(tid=raw['light_cone']['id'],rank=raw['light_cone']['rank']),
        relicList=[dict(tid=r['id'],level=r['level'],main_affix=r['main_affix'],subAffixList=r['sub_affix']) for r in raw['relics']] if not raw.get('saved') else [])
    if raw.get('saved'):form['saved']=raw['saved']
    if edit:
        lead,*team=edit['members']
        form.update(rank=lead['rank'],equipment=dict(tid=lead['weapon'],rank=lead['refine']),team=team)
    cmd=[eng/'bin/node',eng/'fribbels/.leaderboard-build/runLeaderboard.js',choice]
    p=subprocess.run(cmd,input=json.dumps(form),text=True,capture_output=True,timeout=45)
    if p.returncode:
        print(p.stderr[-650:],flush=True)
        raise Unsupported('No usable Fribbels DPS setup for this build or team.')
    out=json.loads(p.stdout.strip().splitlines()[-1])
    if 'error' in out:return out
    if out['ratio'] is None or out['score'] is None:raise Unsupported('No finite benchmark for this role.')
    if role=='dps' and (edit or choice.startswith('team')):
        # Use the native default team with the same lead, LC and eidolons.
        form.pop('team',None)
        try:
            ref=subprocess.run([*cmd[:-1],'default'],input=json.dumps(form),text=True,capture_output=True,timeout=45)
            if not ref.returncode:
                control=benchmark.guard(json.loads(ref.stdout.strip().splitlines()[-1]))
                if control.get('damage'):
                    out['control']={k:control.get(k) for k in ('damage','benchmark','score','team')}
        except subprocess.TimeoutExpired:
            pass
    return benchmark.guard(out)

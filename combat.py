import json, re, subprocess, tempfile, shutil, math, functools, benchmark, os
from pathlib import Path
from collections import Counter, defaultdict

root=Path(__file__).resolve().parent
eng=root/'engines'
rolls=json.loads((root/'affixes.json').read_text())
limits={'HP':298.75,'HP%':5.83,'ATK':19.45,'ATK%':5.83,'DEF':23.15,'DEF%':7.29,'CRIT Rate':3.89,'CRIT DMG':7.77,'Energy Recharge':6.48,'Elemental Mastery':23.31}
def verified_units(sub,ids):
    # Enka publishes individual roll IDs, including upgrades. Use the rounded
    # display value as a check before replacing it with higher precision.
    stat,_,n,v,*_=sub
    code={'HP':2,'HP%':3,'ATK':5,'ATK%':6,'DEF':8,'DEF%':9,'CRIT Rate':20,'CRIT DMG':22,'Energy Recharge':23,'Elemental Mastery':24}.get(stat)
    seq=[str(i) for i in ids if i//10%100==code]
    if not seq or len(seq)!=n or not all(k in rolls for k in seq):return None
    units=sum(rolls[k] for k in seq)
    tolerance=.501 if stat in ('HP','ATK','DEF','Elemental Mastery') else .051
    return units if abs(units*limits[stat]-v)<=tolerance else None

def exact_rolls(sub,ids):
    units=verified_units(sub,ids)
    return sub[3] if units is None else units*limits[sub[0]]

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
def run_gc(text,name,batch=0,screen=False):
    # Each run gets its own private directory, so parallel sims never share files.
    tmp=tempfile.mkdtemp(prefix='buildverse-gc-')
    try:
        config=Path(tmp)/'rotation.txt'
        output=Path(tmp)/'out.json'
        config.write_text(text)
        cmd=[eng/'seeded','-batch',str(batch),'-c',config,'-out',output]
        if screen:cmd.append('-screen')
        # Cloud Run reserves one core for page requests. Single full reports can
        # use the same CPU budget as a group of concurrent screening jobs.
        env=None
        if os.environ.get('BUILDVERSE_HOSTED')=='1' and not screen and not getattr(benchmark.worker,'active',False):
            env=dict(os.environ,GOMAXPROCS=str(min(3,benchmark.PARALLEL)))
        p=subprocess.run(cmd,capture_output=True,timeout=14,env=env)
        if p.returncode or not output.exists():
            raise Unsupported('gcsim rejected the rotation. '+(p.stdout+p.stderr).decode(errors='replace')[:160])
        d=json.loads(output.read_bytes())
    finally:shutil.rmtree(tmp,ignore_errors=True)
    s=d['statistics']
    i=next(i for i,c in enumerate(d['character_details']) if c['name']==name)
    stats=s['character_dps'][i]
    if stats['mean']<=0:raise Unsupported('No personal damage in this rotation.')
    if screen:return dict(damage=stats['mean'])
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

def constellation(text,unit):
    m=re.search(r'(?im)^\s*'+unit+r'\s+char[^;]*?cons\s*=\s*(\d+)',text)
    return int(m[1]) if m else 0

def select_rotation(name,group,choice,edit,rank):
    # Never select by simulated score. Prefer compatible scripts in the lead role.
    members=edit.get('members',[])
    ranks={r['unit']:r['rank'] for r in members} or {name:rank}
    def order(row):
        i,key,team,text=row
        missing=sum(max(0,constellation(text,k)-v) for k,v in ranks.items() if k in team)
        return (missing,i!=0,abs(constellation(text,name)-rank),key)
    group=sorted(group,key=order)
    if members and not edit.get('actions'):
        same=[row for row in group if set(row[2])==set(ranks)]
        if same:
            selected=next((r for r in same if r[1]==choice),None)
            if not selected or order(selected)[0]>order(same[0])[0]:choice=same[0][1]
        else:return group,'',dict(edit,actions=DEFAULT_ACTIONS),True
    return group,choice,edit,False

def teammate_source(row,names):
    if row.get('source'):return row['source']
    unit=row['unit']
    # Prefer a support build with the same companions, weapon and constellation.
    def fit(entry):
        i,key,team,text=entry
        weapon=re.search(r'(?im)^\s*'+unit+r'\s+add\s+weapon\s*=\s*"([^"]+)"',text)
        wid=weapon[1] if weapon else ''
        return (constellation(text,unit)>row['rank'],i==0,-len(set(team)&set(names)),
                weapon_aliases.get(wid,wid)!=weapon_aliases.get(row['weapon'],row['weapon']),
                abs(constellation(text,unit)-row['rank']),key)
    if not templates[unit]:raise Unsupported('Import equipped artifacts for '+unit+' before using this teammate.')
    text=min(templates[unit],key=fit)[3]
    return '\n'.join(re.findall(r'(?im)^\s*'+unit+r'\s+(?:char|add)\s*[^;]*;',text))+'\n'

rotation_issue=benchmark.rotation_issue

def rotation_config(name,data):
    lines=re.findall(r'(?im)^\s*'+name+r'\s+add\s+(?:set|stats)\s*[^;]*;',data)
    clean=re.sub(r'(?im)^\s*'+name+r'\s+(?:char|add)\s+[^;]*;','',data)
    def opts(m):
        return 'options '+re.sub(r'(?i)\b(?:iteration|workers|debug)\s*=\s*\w+','',m[1])+' iteration=1000 workers=4;'
    clean,n=re.subn(r'(?im)^\s*options\s+([^;]*);',opts,clean)
    if not n:clean='options iteration=1000 workers=4;\n'+clean
    return lines,re.sub(r'\n\s*\n','\n',clean)

def stable_default(group,name,base,element,rank):
    # Probe the same role and constellation with reference gear only. No
    # equipped artifact or resulting score is an input to the decision.
    if len(group)<2:return group
    for index,row in enumerate(group[:5]):
        position,_,_,data=row
        if (position==0)!=(group[0][0]==0) or constellation(data,name)>rank:continue
        lines,party=rotation_config(name,data)
        if not lines:continue
        main=benchmark.main_choices('\n'.join(lines),element)
        sets='\n'.join(l for l in lines if re.search(r'\badd\s+set',l))+'\n'
        try:
            for stats in (benchmark.stats_line(name,main,[]),
                          benchmark.reference_line(name,main,Counter(dict.fromkeys(benchmark.high,4)))):
                probe=run_gc(base+sets+stats+party.replace('iteration=1000','iteration=32'),name,7)
                if rotation_issue([probe]):break
            else:return [row,*group[:index],*group[index+1:]]
        except (Unsupported,KeyError,StopIteration):
            continue
    return group

def gi(c,raw,choice,edit=None,reference_cache=None):
    name,base,gear=gi_build(c,raw)
    edit=edit or {}
    group=templates[name]
    rank=(edit.get('lead') or (edit.get('members') or [{}])[0]).get('rank',int(c['rank'][1:]))
    group,choice,edit,auto=select_rotation(name,group,choice,edit,rank)
    options=[dict(id=t,team=team,cons=constellation(cfg,name),requirements={k:constellation(cfg,k) for k in team}) for _,t,team,cfg in group]
    if edit.get('actions'):
        # A custom script has no matching reference preset. Anchor it to the
        # equipped set, with the same set active at all three roll budgets.
        choice='manual'
        group=[(0,choice,[row['unit'] for row in edit['members']],base+gear)]
    if not group:raise Unsupported('No preset for '+name+'. Choose teammates in Edit team.')
    element=dict(Fire='pyro',Water='hydro',Electric='electro',Ice='cryo',Rock='geo',Wind='anemo',Grass='dendro').get(roster[name]['element'],'phys')
    if not choice and not edit.get('members'):
        probe_base=custom_gi(name,base,'',[],edit)[0] if edit.get('lead') else base
        group=stable_default(group,name,probe_base,element,rank)
    def portraits(names):
        return [roster.get(k,{}).get('icon_name') for k in names]
    for index,(_,t,team,data) in enumerate(group):
        if choice and t!=choice:continue
        lines,clean=rotation_config(name,data)
        if not lines:continue
        try:
            preset_party=clean
            if edit:
                base,clean,team=custom_gi(name,base,clean,team,edit)
            def run(equipment,trials,batch=0):
                return run_gc(base+equipment+clean.replace('iteration=1000',f'iteration={trials}'),name,batch,screen=trials in (96,256))
            a=run(gear,1000,1)
            if edit:
                used={x['unit']:x for x in a['members']}
                for row in ([edit['lead']] if 'lead' in edit else edit['members']):
                    if row['unit'] not in used or any(used[row['unit']][k]!=row[k] for k in ('rank','weapon','refine','level')):
                        raise Unsupported('gcsim could not apply all requested equipment. Check your team.')
            reuse=None
            if reference_cache:
                reuse=functools.partial(reference_cache,name,element,base,lines,clean)
            bench=benchmark.evaluate(name,lines,element,run,a,gear,reuse)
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
            notes=[]
            if bench.get('zeroMains',bench['mains'])!=bench['mains']:
                notes.append('Only the 0% baseline uses Energy Recharge sands to keep the rotation running.')
            reason=rotation_issue([a,bench['zero'],bench['reference'],bench['ceiling']])
            if edit.get('actions'):
                notes.append('Estimated rotation · references keep the equipped set.' if auto else 'Custom script · references keep the equipped set.')
                if any(not r.get('source') for r in edit['members'][1:]):
                    notes.append('Some teammates use sample gear and talents.')
                reason=reason or 'Preview only. Choose a compatible preset for a grade.'
            elif any(constellation(data,row['unit'])>row['rank'] for row in a['members']):
                reason='Rotation assumes higher constellations. Choose a compatible preset.'
            if bench.get('warnings') and not reason:
                waits=[WAIT_NOTES[w] for w in bench['warnings'] if w in WAIT_NOTES]
                if waits:notes.append('Rotation caveat · '+', '.join(waits))
            bench['reliability']='preview' if reason else 'preset'
            if len(c['gear'])<5:
                reason='Equip all five artifacts to score this build.'
            bench['notes']=notes
            if reason:
                bench['unranked']=reason
                bench['reliability']='preview'
                if (edit.get('actions') and 'score' in bench and len(c['gear'])==5
                        and not rotation_issue([a,bench['zero'],bench['reference'],bench['ceiling']])):
                    bench['estimate']=bench['score']
            benchmark.guard(bench,reason)
            return dict(actual=a,**bench,presetCons=constellation(data,name),icons=portraits(team),team=team,choice=t,options=options,customRotation='standard' if auto else 'custom' if edit.get('actions') else None)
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
    lines=['active '+lead+';']
    if lead in ('raidenshogun','arlecchino'):lines.append(lead+' skill;')
    lines.append('while 1 {')
    for unit in mates:
        skill={'zhongli':'skill[hold=1]','kaedeharakazuha':'skill, high_plunge',
               'kujousara':'skill, aim','xianyun':'skill, low_plunge'}.get(unit,'skill')
        if unit=='yaemiko':
            lines.extend(['  if .yaemiko.skill.ready { yaemiko skill; }']*3)
        else:lines.append(f'  if .{unit}.skill.ready {{ {unit} {skill}; }}')
        lines.append(f'  if .{unit}.burst.ready {{ {unit} burst; }}')
    def use(ability):
        status=stances().get(lead,{}).get(ability)
        # Action patterns from the pinned gcsim character configs. Leave
        # duration and resource checks to the simulator.
        combo={'xiao':'jump, high_plunge','clorinde':'attack:3, skill',
               'zibai':'attack:4, skill'}.get(lead,'attack')
        hold=f' while .{lead}.status.{status} > 0 {{ {lead} {combo}; }}' if status else ''
        if ability=='skill' and lead=='zibai':
            hold=''' if .zibai.radiance >= 70 { zibai skill; }
            for let i=0; i<4; i=i+1 {
                if !.zibai.status.zibai-skill { break; }
                if .zibai.burst.ready {
                    if .zibai.cons >= 1 { zibai attack; }
                    zibai burst, attack;
                } else { zibai attack:4; }
                while .zibai.status.zibai-skill && .zibai.radiance < 70 { zibai attack; }
                if .zibai.radiance >= 70 { zibai skill; }
            }'''
        if ability=='skill' and lead=='varesa':hold=' varesa attack, high_plunge;'
        if ability=='burst' and lead=='varesa':hold=''
        if ability=='burst' and lead=='arlecchino':return ''
        if ability=='skill' and lead=='hutao':hold=' hutao '+', '.join(['attack:2, charge, jump']*7)+';'
        if lead=='neuvillette':hold=' neuvillette charge:2;' if ability=='burst' else ' neuvillette charge;'
        return f'  if .{lead}.{ability}.ready {{ {lead} {ability};{hold} }}'
    filler={'ganyu':'aim','amber':'aim','tighnari':'aim','lyney':'aim','arlecchino':'charge, attack:4'}.get(lead,'attack')
    first,second=('burst','skill') if lead=='clorinde' else ('skill','burst')
    lines+=[use(first),use(second),f'  {lead} {filler};','}']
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
            clean+=teammate_source(row,names)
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

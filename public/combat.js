const sims=new Map(), pending=new Set()
let mode='dps'
// One benchmark per build: the selected team and rotation, with references on the same team.
function leadEdit(key){return state.edits?.[key]?.members?.[0]||state.leads?.[key]}
function requestFor(b){
 const choice=state.teams?.[b.key]||'',edit=state.edits?.[b.key]
 if(b.p.game==='hsr'||edit)return {choice,edit}
 const item=state.leads?.[b.key],original=b.c.member
 let lead
 const fields=['unit','weapon','refine','level','rank']
 if(item&&fields.some(k=>item[k]!==original?.[k]))lead=Object.fromEntries(fields.map(k=>[k,item[k]]))
 return {choice,edit:lead?{lead}:undefined}
}
function simKey(b){return JSON.stringify([b.key,b.p.fetched,requestFor(b)])}
function result(b){return sims.get(simKey(b))}
async function simulate(b){
 const id=simKey(b),request=requestFor(b)
 if(sims.has(id)||pending.has(id))return
 pending.add(id)
 try{
 await library
 const data=await simulatePost(b,'/simulate/'+b.p.game+'/'+b.p.uid,{cid:b.c.id,session:b.p.session,...request})
 if(JSON.stringify(data.character.gear)!==JSON.stringify(b.c.gear)||JSON.stringify(data.character.weapon)!==JSON.stringify(b.c.weapon)||data.character.rank!==b.c.rank)throw Error('Refresh this UID to load the latest gear.')
 for(const c of b.p.chars)c.member=data.members[c.id]||c.member
 sims.set(id,{...data.sim,account:data.members})
 }catch(e){sims.set(id,{error:e.message})}
 pending.delete(id)
 if((comparing&&state.pinned.includes(b.key))||(!comparing&&current()===b.key))render()
}
function modeBar(){
 return '<div class="modes">'+[['dps','DPS benchmark'],['sub','Substat grades']].map(([k,v])=>`<button data-mode="${k}" class="${mode===k?'chosen':''}">${v}</button>`).join('')+'</div>'
}
const num=v=>Math.round(v).toLocaleString('en-US')
const short=v=>fmt(v/1000)+'K'
const pretty=s=>s[0].toUpperCase()+s.slice(1)
function loadout(b){
 const lead=mode==='dps'&&leadEdit(b.key),hsr=b.p.game==='hsr'
 const w=lead&&gameData?.[b.p.game].weapons[lead.weapon]
 if(!w)return {name:b.c.weapon?.[1]||'Unequipped',rank:b.c.rank,weapon:b.c.weapon}
 return {name:w.name,rank:(hsr?'E':'C')+lead.rank,weapon:[hsr?'image/light_cone_portrait/'+lead.weapon+'.png':w.icon.slice(5),w.name,(hsr?'S':'R')+lead.refine,hsr?80:lead.level]}
}
function simPicker(s){
 if(!s?.options?.length)return ''
 const lead=s.actual?.lead,seen={}
 const names=s.options.map(o=>{
  const base=o.name||o.team.filter(k=>k!==lead).map(k=>gameData?.gi?.units[k]?.name||pretty(k)).join(' · ')+(o.cons?' · C'+o.cons:'')
  seen[base]=(seen[base]||0)+1
  return seen[base]>1?base+' ('+seen[base]+')':base
 })
 // Edited teams without a preset keep their own rotation; presets stay available to switch back.
 const own=s.customRotation&&`<option value="${esc(s.choice)}" selected>${s.customRotation==='standard'?'Custom team · standard loop':'Custom rotation'}</option>`
 return `<label class="picker"><span>Rotation</span><select aria-label="Team and rotation" id="rotation">${own||''}${s.options.map((o,i)=>`<option value="${o.id}" ${!own&&s.choice===o.id?'selected':''}>${esc(names[i])}</option>`).join('')}</select></label>`
}
const statNames={atk:'Flat ATK',hp:'Flat HP',def:'Flat DEF','atk%':'ATK%','hp%':'HP%','def%':'DEF%',em:'Elemental Mastery',cr:'CRIT Rate',cd:'CRIT DMG',er:'Energy Recharge',heal:'Healing Bonus','phys%':'Physical DMG'}
const statLabel=k=>statNames[k]||pretty(k.replace('%',' DMG'))
function rangeText(s){
 if(!s.bounds||s.score==null)return '—'
 const [lo,hi]=s.bounds
 return (lo<0?'Below baseline':fmt(lo)+'%')+' – '+(hi>200?'Above ceiling':(Math.ceil(hi*10)/10).toFixed(1)+'%')
}
function gradeNote(s){
 if(s.score==null||!s.bounds)return ''
 const [lo,hi]=s.bounds
 return gameData.grades.some(([threshold])=>lo<threshold&&hi>=threshold)
  ?'<small class="warn">Range crosses a grade cutoff</small><br>':''
}
function gearNotes(b,s){
 const out=[]
 slots.gi.forEach((slot,i)=>{
  const r=b.c.gear[i]
  if(!r)return out.push(slot+' missing')
  const cap=[0,4,8,12,16,20][r[5]]
  if(r[1]<cap)out.push(slot+' +'+r[1]+' → +'+cap)
  if(r[5]<5)out.push(slot+' is '+r[5]+'★')
 })
 if(s.growth)out.push('Max main stats alone · '+num(s.growth.damage)+' DPS ('+(s.growth.damage>=s.actual.damage?'+':'')+((s.growth.damage/s.actual.damage-1)*100).toFixed(1)+'%)')
 return out.length?'<p class="warn">'+out.map(esc).join(' · ')+'</p>':''
}
function diagnostics(b,s){
 const a=s.actual
 const best=Object.entries(s.gains).sort((x,y)=>y[1]-x[1])
 const timing=a.timing.map(r=>{
  const waits=Object.entries(r.waits).filter(([,v])=>v>=.05).map(([k,v])=>k.replaceAll('_',' ')+' '+v.toFixed(1)+'s')
  return '<tr><td>'+esc(gameData.gi.units[r.unit]?.name||pretty(r.unit))+'</td><td>'+num(r.dps)+'</td><td>'+r.field.toFixed(1)+'s</td><td>'+r.skills.toFixed(1)+'</td><td>'+r.bursts.toFixed(1)+'</td></tr>'+
   (waits.length?'<tr><td colspan="5" class="delay">Waits · '+esc(waits.join(' · '))+'</td></tr>':'')
 }).join('')
 return gearNotes(b,s)+'<details><summary>Team damage and field time</summary>'+
  (s.growth?'<p>The leveling preview keeps your artifact rarity, sets and substats. It excludes future substat upgrades.</p>':'')+
 '<p>'+fmt(100*a.damage/a.teamDamage)+'% of team damage over '+fmt(a.duration)+'s. Counts and times are averages per run.</p>'+
  '<table class="timing"><thead><tr><th>Character</th><th>DPS</th><th>Field</th><th>Skills</th><th>Bursts</th></tr></thead><tbody>'+timing+'</tbody></table></details>'+
  '<details><summary>Party output vs the 100% build</summary>'+partyImpact(s)+'</details><details><summary>Which stats help this build?</summary><p>Estimated personal DPS gain from adding three maximum rolls of one stat to your current gear. Each test uses the same 96 seeds. Small differences can be noise. Healing and shields are excluded.</p>'+
  best.map(([k,v])=>'<div class="gain"><span>'+statLabel(k)+'</span><meter min="0" max="'+(best[0][1]||1)+'" value="'+v+'"></meter><b>'+(v>0?'+'+(100*v).toFixed(2)+'%':'No gain')+'</b></div>').join('')+
  '<p>These gains use your current gear, so stats you have capped show little gain. Piece grades use the 100% build and check whether losing Energy Recharge hurts the rotation.</p></details>'
}
function simView(b,compact=false){return simulationPanel(b,result(b),compact)}
function scoreLabel(s){
 if(s.estimate!=null)return '≈'+fmt(s.estimate)+'%'
 if(s.score==null)return s.unranked?.startsWith('Below')?'Below 0%':'Unranked'
 return fmt(s.score)+'%'
}
function gradeLabel(s){return s.score==null?'':s.grade==='?'?'Below F':s.grade}
function teamIcons(b,s){
 const hsr=b.p.game==='hsr'
 if(hsr)return s.team.map(t=>`<div class="member" title="${esc(t.name+' E'+t.characterEidolon+' · '+t.cone+' S'+t.lightConeSuperimposition)}"><img src="/game/icon/avatar/${t.characterId}.webp" alt="${esc(t.name)}"><small>E${t.characterEidolon}</small></div>`).join('')
 return s.team.map((k,i)=>{
  if(k===s.actual.lead)return ''
  const m=s.actual.members.find(m=>m.unit===k),w=gameData.gi.weapons[m?.weapon]
  return `<div class="member" title="${esc((gameData.gi.units[k]?.name||pretty(k))+' C'+(m?.rank??0)+' · '+(w?.name||m?.weapon||'')+' R'+(m?.refine??1))}">${img(s.icons[i])}<small>C${m?.rank??0}</small></div>`
 }).join('')
}
function simulationPanel(b,s,compact){
 const hsr=b.p.game==='hsr'
 if(!s)return '<div class="scorecard loading"><span class="pct">…</span><small>'+(hsr?'Running Fribbels':'Simulating with gcsim')+'</small></div>'
 if(s.error)return '<p class="error">'+esc(s.error)+'</p><button data-retry="'+b.key+'">Retry</button>'+(compact?'':'<div class="row">'+simPicker(s)+'</div><div class="row"><button data-edit>Edit team</button><button data-reset>Restore preset</button></div>')
 const own=hsr?['Combo DMG',short(s.damage)]:['Personal DPS',num(s.actual.damage)]
 const ref=['100% reference',hsr?short(s.benchmark):num(s.benchmark)]
 const card=`<button class="scorecard" data-breakdown="${b.key}" title="Open the benchmark details"><span class="pct">${scoreLabel(s)}</span><span class="grade">${gradeLabel(s)}</span><small>${s.reliability==='preview'?'Rotation preview':'DPS benchmark'}</small></button>`
 const notes=(s.unranked?'<p class="warn">'+esc(s.unranked)+'</p>':'')+(s.notes||[]).map(n=>'<p class="note">'+esc(n)+'</p>').join('')
 if(compact)return card+line(own)+line(ref)+notes+'<div class="party">'+teamIcons(b,s)+'</div>'
 return `${card}${line(own)}${line(ref)}${notes}${hsr?'':gearNotes(b,s)}
 <div class="team"><span>Team</span><div class="party">${teamIcons(b,s)}</div></div>
 ${state.edits?.[b.key]?.actions?'<p class="note">Custom 90s rotation</p>':simPicker(s)}
 <div class="row"><button data-edit>Edit team</button><button data-breakdown="${b.key}">Details</button></div>${roleButtons(s)}`
}
function breakdown(key){
 const b=build(key),s=result(b),hsr=b.p.game==='hsr'
 const rows=hsr?[['Baseline · 0%',s.baseline],['Benchmark · 100%',s.benchmark],['Perfection · 200%',s.max],['Your combo',s.damage]]:[['Baseline · 0%',s.baseline],['Benchmark · 100%',s.benchmark],['Est. ceiling · 200%',s.max],['Your DPS',s.actual.damage],['Team DPS',s.actual.teamDamage]]
 const rotation=hsr?s.rotation.map((r,i)=>[(i+1)+' · '+r.actionType,r.damage]):Object.entries(s.actual.sources).sort((a,b)=>b[1]-a[1])
 const table=items=>items.map(([k,v])=>line([k,num(v)])).join('')
 modal(`<h2>${esc(b.c.name)} · ${hsr?'Fribbels':'gcsim'} · DPS benchmark</h2>
 ${hsr?'':'<p>'+s.team.map(k=>esc(gameData.gi.units[k]?.name||pretty(k))).join(' · ')+'<br>Rotation '+esc(s.customRotation||s.choice)+'</p>'}
 <h3 class="gold">${s.score==null?scoreLabel(s):fmt(s.score)+'% · '+(s.grade==='?'?'Below F':s.grade)}</h3><p>${fmt(s.ratio)}% of reference damage · ${esc(loadout(b).name)}</p>${table(rows)}
 ${hsr?`<p>Fribbels compares this build with three anchors on its scale from baseline through benchmark to perfection. It evaluates a fixed combo with max level and traces. Combo damage is not a per-second value.</p>
 ${s.team.map(t=>'<p>'+esc(t.name+' E'+t.characterEidolon+' · '+t.cone+' S'+t.lightConeSuperimposition)+'</p>').join('')}`:
 `<p>Mean personal DPS over ${s.actual.n} trials per build. ${s.unranked||'Approximate 95% sampling range · '+rangeText(s)+'.'} Search and modeling uncertainty are additional.</p>
 ${[s.actual,s.zero,s.reference,s.ceiling].some(a=>Object.keys(a.warnings||{}).length)?'<p class="warn">gcsim reported rotation warnings. Check the configurations below before comparing scores.</p>':''}
 <p>All runs keep the selected weapon, talents, character level, constellation, team and rotation. The scale follows Fribbels. 0% uses main stats only. 100% uses 40 rolls (8 per artifact) at 80% of a maximum roll, with 2 rolls in every substat, at most 5 per artifact in one stat and Fribbels’ diminishing returns. 200% uses 45 maximum rolls in legal artifacts. The search may miss the optimum.</p>
 ${gradeNote(s)}${diagnostics(b,s)}<h3>Reference equipment</h3><p>Main stats · ${s.mains.map(statLabel).map(esc).join(' / ')}</p>
 <details><summary>Artifact roll allocations</summary><h3>Benchmark · 100%</h3><p>${Object.entries(s.allocations.benchmark).sort((a,b)=>b[1]-a[1]).map(([stat,n])=>esc(statLabel(stat))+' ×'+n).join(', ')}</p><h3>Estimated ceiling · 200%</h3>${s.allocations.ceiling.map((row,j)=>'<p>'+slots.gi[j]+' · '+Object.entries(row).map(([stat,n])=>esc(statLabel(stat))+' ×'+n).join(', ')+'</p>').join('')}</details>
 ${[s.actual,s.zero,s.reference,s.ceiling].map((a,i)=>'<details><summary>'+['Equipped','Baseline','Benchmark','Estimated ceiling'][i]+' configuration</summary><pre>'+esc(a.config)+'</pre></details>'+(Object.keys(a.warnings||{}).length?'<pre>'+esc(JSON.stringify(a.warnings))+'</pre>':'')).join('')}`}
 ${s.control?'<h3>Teammate impact</h3><p>'+impactText(s)+'</p><p>With the same lead and '+(hsr?'Fribbels default teammates · '+short(s.control.damage)+' combo, '+short(s.control.benchmark)+' reference.':'preset teammates on this rotation · '+num(s.control.damage)+' personal DPS, '+num(s.control.teamDamage)+' team DPS. Both runs use the same seeds. Small changes can be noise.')+'</p>':''}
 <h3>${hsr?'Rotation damage':'DPS by source'}</h3>${table(rotation)}
 <p>The same grade thresholds apply to both games. Reference difficulty varies by team, character and game.</p>`)
}
function ranking(){
 const arr=state.pinned.map(build)
 return mode==='sub'?arr.sort((a,b)=>(b.total??-1)-(a.total??-1)):arr.sort((a,b)=>(result(b)?.score??-Infinity)-(result(a)?.score??-Infinity))
}

const roleNames={buffer:'Buffs',heal:'Healing',shield:'Shields'}
function roleButtons(s){
 return (s.roles||[]).filter(k=>roleNames[k]).map(k=>'<button class="detailsBtn" data-role="'+k+'">'+roleNames[k]+' benchmark</button>').join('')
}
async function roleView(b,role){
 modal('<h2>'+esc(b.c.name)+' · '+roleNames[role]+'</h2><div id="roleOutput">Running Fribbels…</div>')
 const target=$('roleOutput')
 try{
  // Team indices belong to the DPS preset. Only carry explicit team edits across roles.
  const {sim:s,character}=await simulatePost(b,'/simulate/hsr/'+b.p.uid,{cid:b.c.id,session:b.p.session,choice:'default',edit:state.edits?.[b.key],role})
  if(s.error)throw Error(s.error)
  if(s.role!==role||JSON.stringify(character.gear)!==JSON.stringify(b.c.gear))throw Error('Refresh the build and restart the updated server.')
  target.innerHTML='<h3 class="gold">'+(s.score==null?'Unranked':fmt(s.score)+'% · '+esc(s.grade))+'</h3>'+
   (s.unranked?'<p>'+esc(s.unranked)+'</p>':'')+
   [['Baseline · 0%',s.baseline],['Reference · 100%',s.benchmark],['Perfection · 200%',s.max],['Your build',s.damage]].map(([k,v])=>line([k,num(v)])).join('')+
   '<p>Fribbels role score units · '+(state.edits?.[b.key]?'edited team':'role default team')+'. This calculation stays outside the DPS ranking.</p>'+
   s.team.map(t=>'<p>'+esc(t.name+' E'+t.characterEidolon+' · '+t.cone+' S'+t.lightConeSuperimposition)+'</p>').join('')
 }catch(e){target.textContent=e.message}
}
function partyImpact(s){
 const {actual:a,reference:r}=s
 const metrics=[['dps','Team DPS'],['hps','Healing / s'],['shp','Avg. shield HP']]
 const rows=metrics.map(([k,label])=>{
  const x=a.party[k],y=r.party[k]
  if(!x.mean&&!y.mean)return ''
  const diff=x.mean-y.mean,margin=1.96*Math.hypot(x.sd/Math.sqrt(a.n),y.sd/Math.sqrt(r.n))
  return '<tr><td>'+label+'</td><td>'+num(x.mean)+'</td><td>'+num(y.mean)+'</td><td>'+(diff>0?'+':'')+num(diff)+' ± '+Math.ceil(margin)+'</td></tr>'
 }).join('')
 return '<table class="timing"><thead><tr><th>Party total</th><th>Equipped</th><th>100% gear</th><th>Change</th></tr></thead><tbody>'+rows+'</tbody></table>'+
 '<p>Only the lead’s artifacts change. The reference optimizes personal damage. Healing and time-averaged normalized shields include all teammates. Changes show approximate 95% sampling margins per metric.</p>'
}
function impactText(s){
 const delta=(x,y)=>y>0?((x>y?'+':'')+(100*(x/y-1)).toFixed(1)+'%'):'—'
 if(s.actual)return 'Personal '+delta(s.actual.damage,s.control.damage)+' · Party '+delta(s.actual.teamDamage,s.control.teamDamage)
 return 'Combo '+delta(s.damage,s.control.damage)+' · Reference '+delta(s.benchmark,s.control.benchmark)
}

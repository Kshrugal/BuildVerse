const sims=new Map(), pending=new Set()
let mode='dps'
// A Genshin comparison keeps only the lead loadout. A preview uses the full party.
function leadEdit(key){return state.edits?.[key]?.members?.[0]||state.leads?.[key]}
function requestFor(b,preview=false){
 const choice=state.teams?.[b.key]||'',edit=state.edits?.[b.key]
 if(b.p.game==='hsr')return {choice,edit}
 if(preview&&edit)return {choice,edit}
 const item=leadEdit(b.key),original=b.c.member
 let lead
 const fields=['unit','weapon','refine','level','rank']
 if(item&&fields.some(k=>item[k]!==original?.[k]))lead=Object.fromEntries(fields.map(k=>[k,item[k]]))
 return {choice:preview?choice:'',edit:lead?{lead}:undefined}
}
function simKey(b,preview=false){return JSON.stringify([b.key,b.p.fetched,requestFor(b,preview)])}
function result(b){return sims.get(simKey(b))}
function teamResult(b){return sims.get(simKey(b,true))}
function separateTeam(b){
 return b.p.game==='gi'&&(!!state.edits?.[b.key]||!!state.teams?.[b.key]&&state.teams[b.key]!==result(b)?.choice)
}
async function simulate(b,preview=false){
 const id=simKey(b,preview),request=requestFor(b,preview)
 if(sims.has(id)||pending.has(id))return
 pending.add(id)
 try{
 await library
 const data=await post('/simulate/'+b.p.game+'/'+b.p.uid,{cid:b.c.id,...request})
 if(JSON.stringify(data.character.gear)!==JSON.stringify(b.c.gear)||JSON.stringify(data.character.weapon)!==JSON.stringify(b.c.weapon)||data.character.rank!==b.c.rank)throw Error('Refresh this UID to load the latest gear.')
 for(const c of b.p.chars)c.member=data.members[c.id]||c.member
 sims.set(id,{...data.sim,account:data.members})
 }catch(e){sims.set(id,{error:e.message})}
 pending.delete(id)
 if((comparing&&state.pinned.includes(b.key))||(!comparing&&current()===b.key))render()
}
function modeBar(){
 return '<div class="modes">'+[['dps','DPS Benchmark'],['sub','Substat Rolls']].map(([k,v])=>`<button data-mode="${k}" class="${mode===k?'chosen':''}">${v}</button>`).join('')+'</div>'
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
 return !s?.options?.length?'':`<select aria-label="Team and rotation" id="rotation">${s.options.map(o=>`<option value="${o.id}" ${s.choice===o.id?'selected':''}>${esc(o.name||o.team.map(pretty).join(' / ')+' · C'+o.cons+' · '+o.id)}</option>`).join('')}</select>`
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
 return '<h3>Equipped build</h3>'+gearNotes(b,s)+
  (s.growth?'<p>The leveling preview keeps your artifact rarity, sets and substats. It excludes future substat upgrades.</p>':'')+
 '<p>'+fmt(100*a.damage/a.teamDamage)+'% of team damage over '+fmt(a.duration)+'s. Counts and times are averages per run.</p>'+
  '<table class="timing"><thead><tr><th>Character</th><th>DPS</th><th>Field</th><th>Skills</th><th>Bursts</th></tr></thead><tbody>'+timing+'</tbody></table>'+
  partyImpact(s)+'<h3>Which stats help this build?</h3><p>Estimated personal DPS gain from adding three maximum rolls of one stat to your current gear. Each test uses the same 96 seeds. Small differences can be noise. Healing and shields are excluded.</p>'+
  best.map(([k,v])=>'<div class="gain"><span>'+statLabel(k)+'</span><meter min="0" max="'+(best[0][1]||1)+'" value="'+v+'"></meter><b>'+(v>0?'+'+(100*v).toFixed(2)+'%':'No gain')+'</b></div>').join('')+
  '<p>Auto weights use a common reference build so a stat you already capped can still earn gear credit.</p>'
}
function standardPanel(b,s){
 if(!s)return '<div class="loading">Scoring the default team…</div>'
 if(s.error)return '<p class="error">Default team · '+esc(s.error)+'</p>'
 const score=s.score==null?'Unranked':fmt(s.score)+'% · '+(s.grade==='?'?'Below F':s.grade)
 return '<button class="bigscore" data-breakdown="'+b.key+'">'+score+'<br>Build benchmark</button>'+
 '<small>Default team · '+num(s.actual.damage)+' personal DPS</small>'+
 (s.unranked?'<p class="warn">'+esc(s.unranked)+'</p>':'')
}
function simView(b,compact=false){
 if(!compact&&separateTeam(b)){
  const base=result(b),preview=teamResult(b)
  const header=standardPanel(b,base)+'<div class="previewTitle">Selected team</div>'
  if(!preview)return header+'<small>Simulating rotation…</small>'+simPicker({...base,choice:state.teams?.[b.key]})
  return header+teamChange(base,preview,b)+simulationPanel(b,preview,false,true)
 }
 return simulationPanel(b,result(b),compact,false)
}
function simulationPanel(b,s,compact,preview){
 const hsr=b.p.game==='hsr'
 if(!s)return '<div class="loading">'+(hsr?'Running Fribbels':'Searching artifact builds with gcsim')+'…</div>'
 if(s.error)return '<p class="error">'+esc(s.error)+'</p>'+(compact?'':roleButtons(s)+simPicker(s)+'<button class="detailsBtn" data-edit>Team setup</button><button class="detailsBtn" data-reset>Restore preset</button>')
 const score=s.score==null?(s.unranked?.startsWith('Below')?'Below baseline':'Unranked'):fmt(s.score)+'% · '+(s.grade==='?'?'Below F':s.grade)
 if(compact)return `${hsr?'':'<small>Default team benchmark</small>'}<h2 class="gold">${score}</h2><div>${hsr?'Combo DMG · '+short(s.damage):'Personal DPS · '+num(s.actual.damage)}</div>
 <div>100% reference · ${hsr?short(s.benchmark):num(s.benchmark)+' DPS'}</div>
 <small>0% baseline · ${hsr?short(s.baseline):num(s.baseline)+' DPS'}</small>
 <p>${fmt(s.ratio)}% of reference damage${hsr?'':'<br>Team DPS · '+num(s.actual.teamDamage)}</p>
 ${s.unranked?'<p class="warn">'+esc(s.unranked)+'</p>':hsr?'':'<small>95% range · '+rangeText(s)+'</small><br>'+ (s.warnings?.length?'<small class=warn>Cooldown warnings · see details</small><br>':'')}${gradeNote(s)}${!hsr&&s.unranked?gearNotes(b,s):''}<small>${s.team.map(t=>esc(t.name||gameData.gi.units[t]?.name||pretty(t))).join(' · ')}</small><button data-breakdown="${b.key}">Simulation details</button>`
 const team=hsr?s.team.map(t=>`<div class="member" title="${esc(t.name+' · '+t.cone)}"><img src="/game/icon/avatar/${t.characterId}.webp" alt="${esc(t.name)}"><small>E${t.characterEidolon}</small><img class="cone" src="/game/icon/light_cone/${t.lightCone}.webp" alt="${esc(t.cone)}"><small>S${t.lightConeSuperimposition}</small></div>`).join(''):s.team.map((k,i)=>{
 const m=s.actual.members.find(m=>m.unit===k),w=gameData.gi.weapons[m?.weapon]
 return `<div class="member" title="${esc((gameData.gi.units[k]?.name||k)+' · '+(w?.name||m?.weapon))}">${img(s.icons[i])}<small>C${m?.rank??0}</small>${w?img(w.icon.slice(5),'cone'):''}<small>R${m?.refine??1}</small></div>`
 }).join('')
 const stats=hsr?Object.entries(s.stats).map(([k,v])=>line([k+' ↑',k==='ATK'?Math.floor(v):k==='SPD'?fmt(v):fmt(100*v)+'%'])).join(''):[['Team DPS',num(s.actual.teamDamage)],['Reference DPS',num(s.reference.damage)],['Duration',fmt(s.actual.duration)+'s'],['Trials',num(s.actual.n)],['95% range',rangeText(s)]].map(x=>line(x)).join('')
 return `${line(hsr?['Combo DMG',short(s.damage)]:['Personal DPS',num(s.actual.damage)])}
 ${preview?'<button class="detailsBtn" data-teamdetails="'+b.key+'">Team score · '+score+'</button>':'<button class="bigscore" data-breakdown="'+b.key+'">'+score+'<br>'+(hsr?'DPS Benchmark':'Build benchmark')+'</button>'}
 ${!hsr&&!preview?'<small>Default team · used in Compare</small>':''}
 <small>${fmt(s.ratio)}% of reference damage</small>
 ${s.unranked?'<p class="error">'+esc(s.unranked)+'</p>':''}
 ${hsr?'':gearNotes(b,s)}
 <div class="party ${b.p.game}">${team}</div>${state.edits?.[b.key]?.actions?'<small>Custom rotation · 90s</small>':''}${simPicker(s)}${preview?'<button data-defaultteam>Use default team</button>':''}<button class="editTeam"  data-edit>${state.edits?.[b.key]?'Edit custom team':'Edit team & gear'}</button>
 ${!hsr&&!state.edits?.[b.key]?.actions&&s.presetCons>+loadout(b).rank.slice(1)?'<p class="error">Rotation written for C'+s.presetCons+'. Check that your character can perform it.</p>':''}<div class="combat">Combat Stats</div>${stats}<button class="detailsBtn" ${preview?'data-teamdetails':'data-breakdown'}="${b.key}">Simulation details</button>${roleButtons(s)}`
}
function breakdown(key,preview=false){
 const b=build(key),s=preview?teamResult(b):result(b),hsr=b.p.game==='hsr'
 const rows=hsr?[['Baseline · 0%',s.baseline],['Benchmark · 100%',s.benchmark],['Perfection · 200%',s.max],['Your combo',s.damage]]:[['Baseline · 0%',s.baseline],['Benchmark · 100%',s.benchmark],['Est. ceiling · 200%',s.max],['Your DPS',s.actual.damage],['Team DPS',s.actual.teamDamage]]
 const rotation=hsr?s.rotation.map((r,i)=>[(i+1)+' · '+r.actionType,r.damage]):Object.entries(s.actual.sources).sort((a,b)=>b[1]-a[1])
 const table=items=>items.map(([k,v])=>line([k,num(v)])).join('')
 modal(`<h2>${esc(b.c.name)} · ${hsr?'Fribbels':preview?'Selected team':'Default team'}</h2>
 ${hsr?'':'<p>'+s.team.map(k=>esc(gameData.gi.units[k]?.name||pretty(k))).join(' · ')+'<br>Rotation '+esc(preview&&state.edits?.[key]?.actions?'Custom':s.choice)+'</p>'}
 <h3 class="gold">${s.score==null?'Unranked':fmt(s.score)+'% · '+(s.grade==='?'?'Below F':s.grade)}</h3><p>${fmt(s.ratio)}% of reference damage · ${esc(loadout(b).name)}</p>${table(rows)}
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
  const {sim:s,character}=await post('/simulate/hsr/'+b.p.uid,{cid:b.c.id,choice:'default',edit:state.edits?.[b.key],role})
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
 return '<h3>Impact of the lead’s gear</h3><table class="timing"><thead><tr><th>Party total</th><th>Equipped</th><th>100% gear</th><th>Change</th></tr></thead><tbody>'+rows+'</tbody></table>'+
 '<p>Only the lead’s artifacts change. The reference optimizes personal damage. Healing and time-averaged normalized shields include all teammates. Changes show approximate 95% sampling margins per metric.</p>'
}
function teamChange(base,s,b){
 if(!s?.actual)return ''
 if(s.control)return '<small>Edited teammates vs preset · same rotation<br>'+impactText(s)+'</small>'
 if(!base?.actual)return ''
 if(base.choice!==s.choice||state.edits?.[b.key]?.actions)return '<small>Different rotation · damage changes include timing and target effects.</small>'
 const delta=(x,y)=>y>0?((x>y?'+':'')+(100*(x/y-1)).toFixed(1)+'%'):'—'
 return '<small>Same rotation vs default<br>Personal '+delta(s.actual.damage,base.actual.damage)+' · Party '+delta(s.actual.teamDamage,base.actual.teamDamage)+'</small>'
}

function impactText(s){
 const delta=(x,y)=>y>0?((x>y?'+':'')+(100*(x/y-1)).toFixed(1)+'%'):'—'
 if(s.actual)return 'Personal '+delta(s.actual.damage,s.control.damage)+' · Party '+delta(s.actual.teamDamage,s.control.teamDamage)
 return 'Combo '+delta(s.damage,s.control.damage)+' · Reference '+delta(s.benchmark,s.control.benchmark)
}

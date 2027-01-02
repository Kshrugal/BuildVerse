const $=id=>document.getElementById(id)
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const img=(src,cls='')=>src?'<img class="'+cls+'" alt="" src="/img/'+esc(src)+'" onerror="this.style.visibility=\'hidden\'">':''
const games={hsr:'Star Rail',gi:'Genshin'}
const slots={hsr:['Head','Hands','Body','Feet','Sphere','Rope'],gi:['Flower','Plume','Sands','Goblet','Circlet']}
const presets={'ATK / CRIT':{'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75},'HP / CRIT':{'CRIT Rate':1,'CRIT DMG':1,'HP%':.75},'DEF / CRIT':{'CRIT Rate':1,'CRIT DMG':1,'DEF%':.75},'CRIT only':{'CRIT Rate':1,'CRIT DMG':1}}
let state=JSON.parse(localStorage.getItem('buildverse1')||'{"profiles":{},"selection":{},"pinned":[],"prefs":{}}')
const {profiles,selection,prefs}=state
for(const k in state.teams)if(state.teams[k]==='custom')delete state.teams[k]
function prunePins(){
 state.pinned=state.pinned.filter(k=>{
  const [pid,id]=k.split(':')
  return profiles[pid]?.chars.some(c=>c.id===id)
 })
}
prunePins()
let comparing=false
const save=()=>{try{localStorage.setItem('buildverse1',JSON.stringify(state))}catch{$('notice').textContent='Browser storage full. Changes will last for this tab only.'}}
function build(key){
 const [pid,i]=key.split(':')
 const p=profiles[pid],c=p.chars.find(x=>x.id===i)
 const unit=c.member?.unit||c.id,sim=p.game==='gi'&&result({key,p,c})
 const auto=p.game==='hsr'?gameData?.hsrWeights?.[unit]:sim?.autoWeights
 // Ideal main stats per slot: Fribbels metadata for Star Rail, the 100% reference build for Genshin.
 const mains=p.game==='hsr'?gameData?.hsrMains?.[unit]:sim?.mains&&{2:[statLabel(sim.mains[2])],3:[statLabel(sim.mains[3])],4:[statLabel(sim.mains[4])]}
 const pref=prefs[key]||{label:'Auto',weights:auto||{}}
 const weights=p.game==='hsr'?speedWeights(pref.weights,state.speed?.[key]):pref.weights
 return {p,c,key,pid,...pref,weights,mains,...summary(p.game,c,weights,mains)}
}
const current=()=>state.pid+':'+selection[state.pid]
function activate(pid){
 state.pid=pid
 const p=profiles[pid]
 $('game').value=p.game;$('uid').value=p.uid
 comparing=false
 $('notice').textContent=''
 render()
}
async function load(e){
 e?.preventDefault()
 if($('load').disabled)return
 const game=$('game').value,uid=$('uid').value,pid=game+uid
 $('load').disabled=true;$('notice').textContent='Loading public showcase…'
 try{
 const response=await request('/api/'+game+'/'+uid)
 if(response.status===429)throw Error('Too many lookups. Wait a minute and try again.')
 if(!response.ok)throw Error('Could not load this UID. Check the game and UID, or retry when the profile service is available.')
 const p=await response.json()
 if(!p.chars.length)throw Error('No visible characters. Enable your public character showcase and character details in game.')
 releaseImport(pid)
 profiles[pid]=p
 if(!p.chars.some(c=>c.id===selection[pid]))selection[pid]=p.chars[0].id
 prunePins()
 activate(pid)
 }catch(err){$('notice').textContent=err.message}
 finally{$('load').disabled=false}
}
document.querySelector('form').onsubmit=load
$('game').onchange=()=>{$('uid').value='';$('uid').focus()}
function emblem(k){
 const stat=k.replace(/ ↑$/,'').replace(/%$/,'')
 const key={ATK:'Attack',HP:'MaxHP',DEF:'Defence',SPD:'Speed','CRIT Rate':'CriticalChance','CRIT DMG':'CriticalDamage','Break Effect':'BreakUp','Effect RES':'StatusResistance','Effect Hit Rate':'StatusProbability'}[stat]
 if(key)return '<img class="statIcon" src="/game/icon/property/Icon'+key+'.webp" alt="">'

 const paths=k.startsWith('HP')?'M12 21 3 12Q-1 3 7 3Q10 3 12 7Q14 3 17 3Q25 3 21 12Z':k.startsWith('DEF')?'M12 2 21 6V13Q19 19 12 22Q5 19 3 13V6Z':k.startsWith('ATK')?'M3 21 9 15M5 11 13 19M8 13 17 3 22 2 21 7 11 16Z':k.includes('CRIT')?'M12 1 14 9 22 5 16 12 23 15 15 15 12 23 10 16 2 19 8 12 2 8 10 9Z':k==='SPD'?'M2 18 13 3 12 10 21 7 13 21 14 14Z':'M12 2 22 12 12 22 2 12Z M12 8 16 12 12 16 8 12Z'
 return '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="'+paths+'"/></svg>'
}
function line([k,v,n,raw],cls='',title=''){
 if(k==='SPD'&&n&&raw!=null)v=fmt(raw)
 return `<div class="line ${cls}"${title?' title="'+esc(title)+'"':''}>${emblem(k)}<span>${esc(k)}</span><i></i>${n>1?'<small>'+'›'.repeat(n-1)+'</small>':''}<b>${esc(v)}</b></div>`
}
const scoreText=(n,r)=>n==null?'—':fmt(n)+' ('+(r||grade(n))+')'
function gearCard(b,i){
 const {p,c,scores}=b,r=c.gear[i],slot=slots[p.game][i]
 if(!r)return '<div class="piece empty">'+slot+'<small>Empty</small></div>'
 const rating=b.ratings[i]
 return `<div class="piece" title="${esc(slot+' · '+r[2]+' · '+r[5]+'★')}"><div class="piecehead">${img(r[0])}<span>${esc(slot)}<small>${esc(r[2])}</small></span><b>+${r[1]}</b></div>${line(r[3],'main')}<div class="subs">${r[4].map(s=>line(s)).join('')}</div><div class="piecescore"><button class="explainPiece" data-piece="${i}" title="Show score calculation">Score</button><b>${scores[i]==null?'—':fmt(scores[i])}</b><em class="g${rating.replace('+','p').replace('?','q')}">${rating}</em></div></div>`
}
function explainPiece(b,i){
 const piece=b.c.gear[i],d=pieceDetail(b.p.game,piece,b.weights,i,b.mains)
 if(!d)return gearHelp()
 const rows=d.lines.map(l=>'<tr><td>'+esc(l.stat)+'</td><td>'+l.rolls.toFixed(2)+'</td><td>'+l.weight.toFixed(2)+'</td><td>'+l.points.toFixed(2)+'</td></tr>').join('')
 modal('<h2>'+esc(slots[b.p.game][i])+' · '+scoreText(b.scores[i],b.ratings[i])+'</h2>'+
 '<table class="timing"><thead><tr><th>Stat</th><th>Max rolls</th><th>Weight</th><th>Points</th></tr></thead><tbody>'+rows+'</tbody></table>'+
 '<p>Each stat earns 100 × maximum-roll equivalents × weight ÷ '+d.ideal.toFixed(2)+'. That denominator is the ideal weighted total for '+esc(d.main)+'. The result is capped at 100.</p>'+
 (b.ratings[i]==='?'?'<p>Only five-star pieces with a useful main stat receive a letter grade.</p>':'')+
 '<p>Changing weights affects piece grades only. The damage simulation uses equipped stats.</p>')
}
function sets(c){
 const sets=new Map()
 for(const r of Object.values(c.gear))sets.set(r[2],[r[0],(sets.get(r[2])?.[1]||0)+1])
 return [...sets].map(([k,[src,n]])=>`<div class="set">${img(src)}<span>${esc(k)}</span><b>×${n}</b></div>`).join('')
}
function speedPicker(key){
 const selected=state.speed?.[key]??'auto'
 return '<label class="speed" title="Changes relic grades only. Combat speed stays equipped.">Relic SPD weight <select id="speed">'+[['auto','Auto'],[1,'100%'],[0,'0%']].map(([v,label])=>'<option value="'+v+'" '+(selected===v?'selected':'')+'>'+label+'</option>').join('')+'</select></label>'
}
function substatPanel(b){
 const {p,c,total,label}=b
 return `<button class="scorecard" data-info><span class="pct">${total==null?'—':fmt(total)}</span><span class="grade">${total==null?'':grade(total)}</span><small>Average piece score</small></button>
 <div class="setlist">${sets(c)}</div>
 <label class="picker"><span>Weights</span><select id="preset">${['Auto',...Object.keys(presets),'Custom'].map(x=>'<option '+(label===x?'selected':'')+'>'+x+'</option>').join('')}</select></label>
 <div class="weights">${weightList(b)}</div>
 <div class="row"><button data-weights>Edit weights</button><button data-info>How grades work</button></div>`
}
const elementColors={Electro:'167 110 255',Pyro:'255 110 80',Hydro:'70 150 255',Cryo:'140 215 240',Anemo:'90 215 180',Geo:'240 185 70',Dendro:'140 205 80',Physical:'200 200 210',Fire:'255 110 80',Ice:'140 215 240',Lightning:'190 110 255',Wind:'90 215 180',Quantum:'120 110 240',Imaginary:'245 215 90'}
const artKey=b=>b.p.game+':'+b.c.id
function portrait(b){
 const {p,c}=b,fan=state.art?.[artKey(b)]
 const src=fan?'<img class="splash fan" alt="" referrerpolicy="no-referrer" data-official="/img/'+esc(c.art)+'" src="'+esc(fan.url)+'" onerror="this.onerror=null;this.src=this.dataset.official">':img(c.art,'splash')
 return `<div class="art" data-unit="${c.id}">${src}
 <button class="artedit" data-art title="Use credited fan art">Art</button>
 <div class="arttags"><span class="tag">${esc(p.name)} · ${p.uid}</span><span class="tag">${fan?'Art by '+esc(fan.artist):'Official art · HoYoverse'}</span></div></div>`
}
function weaponCard(b){
 const w=loadout(b).weapon,hsr=b.p.game==='hsr'
 if(!w)return '<div class="weapon"><span>No weapon</span></div>'
 // Star Rail light cones have tall official art; Genshin uses the weapon's wish art when Enka has it.
 const art=hsr?img(w[0],'conebg'):w[0]?.startsWith('UI_EquipIcon')?img(w[0].replace('UI_EquipIcon','UI_Gacha_EquipIcon'),'conebg'):''
 return `<div class="weapon banner" data-cone="${esc(w[0])}">${art}<div class="conetag">${hsr?'':img(w[0])}<span><b>${esc(w[1])}</b><small>${esc(w[2]+' · Lv'+w[3])}</small></span></div></div>`
}
// Star Rail stats view: Basic shows the imported sheet stats, Combat swaps the same rows
// for Fribbels' in-combat stats with the selected team's buffs. Remembered per browser.
let statView='basic'
try{if(localStorage.getItem('buildverseStatView')==='combat')statView='combat'}catch{}
const statNumber=v=>parseFloat(String(v).replace(/[%,]/g,''))
// Same rounding as the imported sheet stats in server.py.
function combatText(i,v){
 if(i<3)return String(Math.floor(v))
 if(i===3)return v.toFixed(1)
 return (Math.floor(v*1000+1e-5)/10).toFixed(1)+'%'
}
function statSwitch(b){
 if(b.p.game!=='hsr')return ''
 return '<div class="statview" role="group" aria-label="Stats view">'+[['basic','Basic','Stats outside combat, as imported'],['combat','Combat',"Stats in combat with the selected team's buffs, as Fribbels shows them"]].map(([k,t,h])=>'<button type="button" data-statview="'+k+'" class="'+(statView===k?'chosen':'')+'" aria-pressed="'+(statView===k)+'" title="'+esc(h)+'">'+t+'</button>').join('')+'</div>'
}
function statRows(b){
 const s=b.p.game==='hsr'&&statView==='combat'?result(b):null
 const combat=s?.combat?.length===b.c.stats.length?s.combat:null
 return b.c.stats.map((row,i)=>{
  if(!combat||!Number.isFinite(combat[i]))return line(row)
  const text=combatText(i,combat[i]),base=statNumber(row[1]),now=statNumber(text)
  const diff=now-base,flat=i<4
  const delta=(diff>0?'+':'−')+(flat?(i===3?Math.abs(diff).toFixed(1):String(Math.round(Math.abs(diff)))):Math.abs(diff).toFixed(1)+'%')
  const title='Basic '+row[1]+' · Combat '+text+(Math.abs(diff)>0.05?' ('+delta+')':'')
  return line([row[0],text,row[2],row[3]],diff>0.0001?'buffed':diff<-0.0001?'lowered':'',title)
 }).join('')
}
function header(b){
 const {p,c}=b
 const elem=c.symbol?img(c.symbol,'elem'):'<span class="elemchip" style="--el:'+(elementColors[c.element]||'200 200 210')+'">'+esc(c.element||'')+'</span>'
 return `<div class="charhead">${elem}<span class="stars">${'★'.repeat(c.stars)}</span>${c.path?img(c.path,'elem'):'<span class="elemspacer"></span>'}</div>
 <h1>${esc(c.name)}</h1><div class="lvl">Lv ${c.lv} · ${loadout(b).rank}${statSwitch(b)}</div>`
}
function ruler(b){
 const s=result(b)
 if(!s||s.score==null)return ''
 const pos=v=>Math.max(0,Math.min(100,v/2))
 const ticks=[[0,'0%'],[40,'F'],[60,'C'],[80,'A'],[90,'S'],[100,'SS'],[113,'SSS'],[130,'WTF'],[150,''],[200,'200%']]
 return `<section class="card ruler"><div class="rulerhead"><b>DPS benchmark scale</b><small>0% main stats only · 100% eight rolls per piece at 80% quality · 200% optimized maximum rolls</small></div>
 <div class="bar"><div class="fill"></div>${ticks.map(([v,l])=>`<span class="tick" style="left:${pos(v)}%"><i></i><small>${l}</small></span>`).join('')}<span class="marker" style="left:${pos(s.score)}%"><b>${fmt(s.score)}% · ${gradeLabel(s)}</b></span></div></section>`
}
function showcase(b){
 const {p,c,key}=b,lead=mode==='dps'&&leadEdit(key),w=loadout(b).weapon
 const pinned=state.pinned.includes(key)
 return `<div class="topbar">
 <div class="profiles">${Object.entries(profiles).map(([id,x])=>`<button class="avatar ${x===p?'selected':''}" data-profile="${id}" title="${esc(x.name)} · ${games[x.game]} · ${x.uid}">${img(x.chars.find(h=>h.id===selection[id])?.icon)}</button>`).join('')}<button class="avatar add" data-new title="Import another UID">+</button></div>
 <div class="roster">${p.chars.map((x,i)=>`<button class="avatar ${x===c?'selected':''}" data-char="${i}" aria-label="${esc(x.name)}" title="${esc(x.name)} · ${x.rank} · ${esc(x.weapon?.[1]||'Unequipped')}">${img(x.icon)}</button>`).join('')}</div></div>
 <div class="toolbar"><div class="who"><b>${esc(p.name)}</b><small>${games[p.game]} · ${p.uid}</small></div>${modeBar()}<div class="actions"><button class="${pinned?'':'blue'}" data-pin="${key}">${pinned?'✓ In compare':'+ Compare'}</button><button data-card title="Save the showcase as an image">Save image</button><button data-refresh title="Updated ${esc(new Date(p.fetched*1000).toLocaleString())}">Refresh</button><button data-remove>Remove</button></div></div>
 <div class="layout ${p.game}" style="--seed:${elementColors[c.element]||'79 140 255'}">
 <div class="artcol">${portrait(b)}${weaponCard(b)}</div>
 <div class="card statcol">${header(b)}
 ${lead?'<p class="note">Simulating '+esc(w?.[1]||'no weapon')+' '+esc(w?.[2]||'')+'. Stats below are imported.</p>':''}<div class="statlist">${statRows(b)}</div>
 ${p.game==='gi'&&c.member?.talents?'<small class="muted talents">Talents '+c.member.talents.join(' / ')+'</small>':''}
 <div class="panel">${p.game==='hsr'?speedPicker(key):''}${mode==='dps'?simView(b):substatPanel(b)}</div></div>
 <div class="gear">${slots[p.game].map((_,i)=>gearCard(b,i)).join('')}${p.game==='gi'?'<div class="piece rolls"><div class="piecehead"><span>Roll count<small>Across all five artifacts</small></span></div><div class="subs">'+rollLines(c)+'</div></div>':''}</div>
 </div>
 ${mode==='dps'?ruler(b):''}`
}
function rollLines(c){
 const rolls={}
 for(const r of Object.values(c.gear))for(const [name,,n] of r[4])rolls[name]=(rolls[name]||0)+n
 return Object.entries(rolls).sort((a,b)=>b[1]-a[1]).map(x=>line(x)).join('')
}
function weightList(b){
 if(b.label==='Auto'&&!Object.values(b.weights).some(Boolean))return '<small class="muted">'+(result(b)?'No automatic weights. Choose a preset.':'Measuring weights…')+'</small>'
 return (b.label==='Auto'?'<small class="muted">'+(b.p.game==='gi'?'Measured on the 100% build':'Fribbels character weights')+'</small>':'')+Object.entries(b.weights).filter(x=>x[1]).sort((x,y)=>y[1]-x[1]).map(([k,v])=>'<div class="weight"><span>'+esc(k)+'</span><b>'+v+'</b></div>').join('')
}
function board(){
 const list=ranking()
 return `<section class="board"><div class="toolbar"><div class="who"><b>Compare</b><small>${list.length} build${list.length===1?'':'s'}</small></div>${modeBar()}<div class="actions">${list.length?'<button data-save>Export PNG</button>':''}<button data-scale>How scores work</button></div></div>
 <div class="cards">${list.map(b=>`<article class="card"><button class="remove" data-pin="${b.key}" aria-label="Remove from compare">×</button><div class="cardhead"><button class="avatar" data-open="${b.key}">${img(b.c.icon)}</button><div><h2>${esc(b.c.name)}</h2><small>${esc(b.p.name)} · ${games[b.p.game]} · ${loadout(b).rank} · ${esc(loadout(b).weapon?.[2]||'—')}</small></div></div>
 ${mode==='dps'?simView(b,true):`<button class="scorecard" data-info><span class="pct">${b.total==null?'—':fmt(b.total)}</span><span class="grade">${b.total==null?'':grade(b.total)}</span><small>Average piece score</small></button>
 ${slots[b.p.game].map((slot,j)=>line([slot,b.c.gear[j]?scoreText(b.scores[j],b.ratings[j]):'Empty'])).join('')}`}</article>`).join('')}
 <article class="card empty"><p>Add builds with <b>+ Compare</b> on a character.</p><button data-home>Back to showcase</button></article></div></section>`
}
function selectTeam(key,choice){
 const b=build(key)
 if(b.p.game==='gi'){
  const lead=requestFor(b).edit?.lead
  if(lead){state.leads??={};state.leads[key]=lead}
  else delete state.leads?.[key]
 }
 delete state.edits?.[key]
 state.teams??={}
 state.teams[key]=choice
 render()
}
function render(){
 save()
 $('home').classList.toggle('active',!comparing)
 $('compare').classList.toggle('active',comparing)
 $('compare').textContent='Compare'+(state.pinned.length?' · '+state.pinned.length:'')
 const lastScroll=document.querySelector('.roster')?.scrollLeft||0
 $('screen').innerHTML=comparing?board():state.pid?showcase(build(current())):'<p>Enter a UID above to load a public character showcase.</p>'
 // Blurred official splash behind the page, as in the Fribbels showcase.
 const splash=!comparing&&document.querySelector('.art img')
 document.body.style.setProperty('--art',splash?'url("'+splash.getAttribute('src')+'")':'none')
 tint()
 const strip=document.querySelector('.roster')
 if(strip){strip.scrollLeft=lastScroll;const a=strip.querySelector('.selected');if(a&&(a.offsetLeft+a.offsetWidth>strip.clientWidth+lastScroll||a.offsetLeft<lastScroll))strip.scrollLeft=a.offsetLeft-strip.clientWidth/2}
 if(state.pid)(comparing?state.pinned:[current()]).forEach(k=>{
 const b=build(k)
 if(mode==='dps'||(b.p.game==='gi'&&!prefs[k])||(b.p.game==='hsr'&&statView==='combat'))simulate(b)
 })
 if($('rotation'))$('rotation').onchange=e=>{
 selectTeam(current(),e.target.value)
 }
 if($('speed'))$('speed').onchange=e=>{
 state.speed??={}
 if(e.target.value==='auto')delete state.speed[current()]
 else state.speed[current()]=Number(e.target.value)
 render()
 }
 if($('preset'))$('preset').onchange=e=>{
 const label=e.target.value
 if(label==='Auto'){delete prefs[current()];render();return}
 if(label==='Custom'){weights();render();return}
 prefs[current()]={label,weights:presets[label]};render()
 }
}

// Showcase color from the portrait, like the Fribbels card tint. Cross-origin fan art keeps the element color.
function tint(){
 const im=document.querySelector('.art .splash'),layout=document.querySelector('.layout')
 if(!im||!layout)return
 const run=()=>{try{
  const cv=document.createElement('canvas'),x=cv.getContext('2d',{willReadFrequently:true});cv.width=cv.height=40
  x.drawImage(im,0,0,40,40);const d=x.getImageData(0,0,40,40).data;let r=0,g=0,bl=0,w=0
  for(let i=0;i<d.length;i+=4){
   const mx=Math.max(d[i],d[i+1],d[i+2]),mn=Math.min(d[i],d[i+1],d[i+2])
   if(d[i+3]<128||mx<70)continue
   const wt=((mx-mn)/mx)**2;r+=d[i]*wt;g+=d[i+1]*wt;bl+=d[i+2]*wt;w+=wt
  }
  if(w>1){const k=255/Math.max(r/w,g/w,bl/w,1);layout.style.setProperty('--seed',[r,g,bl].map(v=>Math.round(Math.min(255,v/w*k*.85))).join(' '))}
 }catch{}}
 im.complete&&im.naturalWidth?run():im.addEventListener('load',run,{once:true})
}
function artEditor(){
 const b=build(current()),k=artKey(b),a=state.art?.[k]||{}
 modal(`<h2>Character art</h2><p>Use fan art you like for ${esc(b.c.name)}. Paste a direct image link and the artist's name. The credit shows on the portrait. Please don't use AI-generated art.</p>
 <label class="picker"><span>Image link</span><input id="artUrl" type="url" placeholder="https://…" value="${esc(a.url||'')}"></label>
 <label class="picker"><span>Artist</span><input id="artArtist" maxlength="40" placeholder="Name or handle" value="${esc(a.artist||'')}"></label>
 <div class="applybar"><span id="editError"></span>${a.url?'<button id="artReset">Use official art</button>':''}<button class="blue" id="artSave">Save</button></div>`)
 $('modal').onclick=e=>{
  const id=e.target.closest('button')?.id
  if(id==='artReset'){delete state.art[k];dialog.close();render()}
  if(id!=='artSave')return
  const url=$('artUrl').value.trim(),artist=$('artArtist').value.trim()
  if(!/^https:\/\/\S+$/.test(url))return $('editError').textContent='Use an https image link.'
  if(!artist)return $('editError').textContent='Add the artist so the art is credited.'
  state.art??={};state.art[k]={url,artist};dialog.close();render()
 }
}
async function toData(url){
 const r=await fetch(url);if(!r.ok)throw Error('image')
 const blob=await r.blob()
 return new Promise(ok=>{const f=new FileReader();f.onload=()=>ok(f.result);f.readAsDataURL(blob)})
}
// Save the showcase card as a PNG: the live markup is drawn through an SVG foreignObject.
async function exportCard(){
 const node=document.querySelector('.layout');if(!node)return
 $('notice').textContent='Preparing image…'
 const css=await fetch('/style.css').then(r=>r.text())
 const wrap=document.createElement('div')
 wrap.className='exportwrap';wrap.style.width=node.offsetWidth+40+'px'
 const clone=node.cloneNode(true);wrap.append(clone)
 const ruler=document.querySelector('.ruler');if(ruler)wrap.append(ruler.cloneNode(true))
 const speed=wrap.querySelector('.speed')
 if(speed)speed.textContent='Relic SPD weight · '+Math.round(100*(build(current()).weights.SPD||0))+'%'
 wrap.querySelectorAll('.artedit,.row,.picker,.roles,details').forEach(x=>x.remove())
 await Promise.all([...wrap.querySelectorAll('img')].map(async im=>{
  try{im.src=await toData(im.getAttribute('src'))}
  catch{try{if(im.dataset.official)im.src=await toData(im.dataset.official);else im.remove()}catch{im.remove()}}
 }))
 const h=node.offsetHeight+(ruler?ruler.offsetHeight+10:0)+40,w=node.offsetWidth+40
 const html=new XMLSerializer().serializeToString(wrap)
 const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml"><style>${css.replace(/body::before[^}]*}|body::after[^}]*}/g,'')}</style>${html}</div></foreignObject></svg>`
 const pic=new Image();pic.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)
 try{await pic.decode()}catch{$('notice').textContent='Could not draw the image.';return}
 const cv=document.createElement('canvas');cv.width=w*2;cv.height=h*2
 const x=cv.getContext('2d');x.scale(2,2);x.drawImage(pic,0,0)
 const url=cv.toDataURL('image/png')
 $('notice').textContent=''
 const b=build(current())
 modal('<h2>Showcase image</h2><img alt="Showcase preview" style="width:100%;border-radius:10px"><p><a download="BuildVerse-'+esc(b.c.name.replace(/\W+/g,'-'))+'.png">Download PNG</a></p>')
 dialog.classList.add('wide')
 $('modal').querySelector('img').src=url;$('modal').querySelector('a').href=url
}
const dialog=document.querySelector('dialog')
// Gentle parallax on the splash art. Motion is skipped when reduced motion is preferred.
document.addEventListener('pointermove',e=>{
 const a=e.target.closest?.('.art');if(!a||matchMedia('(prefers-reduced-motion: reduce)').matches)return
 const r=a.getBoundingClientRect()
 a.style.setProperty('--px',((e.clientX-r.left)/r.width-.5)*-14+'px')
 a.style.setProperty('--py',((e.clientY-r.top)/r.height-.5)*-10+'px')
})
document.addEventListener('pointerout',e=>{
 const a=e.target.closest?.('.art')
 if(a&&!a.contains(e.relatedTarget)){a.style.removeProperty('--px');a.style.removeProperty('--py')}
})
dialog.onclose=()=>{if(dialog.open)return;dialog.classList.remove('wide');$('modal').oninput=$('modal').onchange=$('modal').onclick=null}
$('fileImport').onclick=importRoster
$('help').onclick=explain
function modal(html){$('modal').innerHTML=html;dialog.showModal()}
$('close').onclick=()=>dialog.close()
const gearHelp=()=>modal(`<h2>Artifact and relic grades</h2><p>Grades follow the <a href="https://github.com/fribbels/hsr-optimizer/blob/main/docs/guides/en/stat-score.md" target="_blank">Fribbels relic scorer</a> in both games. Each substat counts in maximum rolls, so roll quality matters, and is multiplied by the character’s weight for that stat. Flat HP, ATK and DEF count for 40% of the matching percentage weight.</p><p>The score is a percentage of an ideal piece with the same main stat: six maximum rolls in the best stat and one in each of the next three. Every 5% is one grade, from F to WTF+. A piece gets ? when its main stat has no value for the character or it is below five stars.</p><p>Star Rail uses Fribbels’ own character weights. Genshin weights are measured on the 100% reference build: the damage gain from four maximum rolls of each stat, relative to the best stat, in quarter steps. CRIT Rate and CRIT DMG share one weight, as in Fribbels. Healers and supports may need manual weights.</p><p>Grades describe substats only. The DPS benchmark measures the whole build.</p>`)
function weights(){
 const b=build(current())
 modal('<h2>Stat weights</h2>'+Object.keys(maxima[b.p.game]).slice(3).map(k=>`<label class="weight">${k}<select data-stat="${k}">${[0,.25,.5,.75,1].map(v=>'<option '+(v===(b.weights[k]||0)?'selected':'')+'>'+v+'</option>').join('')}</select></label>`).join('')+'<button class="blue" id="apply">Apply weights</button>')
 $('apply').onclick=()=>{
 const w=Object.fromEntries([...document.querySelectorAll('[data-stat]')].map(s=>[s.dataset.stat,+s.value]))
 if(!Object.values(w).some(Boolean))return alert('Select at least one nonzero weight.')
 delete state.speed?.[b.key]
 prefs[b.key]={label:'Custom',weights:w};dialog.close();render()
 }
}
$('home').onclick=()=>{comparing=false;render()}
$('compare').onclick=()=>{comparing=true;render()}
$('screen').onclick=e=>{
 const d=e.target.closest('button')?.dataset
 if(!d)return
 if('edit'in d)return teamEditor(build(current())).catch(e=>$('notice').textContent=e.message)
 if(d.piece!=null)return explainPiece(build(current()),Number(d.piece))
 if(d.retry){sims.delete(simKey(build(d.retry)));return render()}
 if(d.role)return roleView(build(current()),d.role)
 if('reset'in d){delete state.leads?.[current()];delete state.edits?.[current()];delete state.teams?.[current()];sims.clear();return render()}
 if('scale'in d)return explain()
 if(d.mode){mode=d.mode;return render()}
 if(d.statview){statView=d.statview==='combat'?'combat':'basic';try{localStorage.setItem('buildverseStatView',statView)}catch{};return render()}
 if(d.breakdown)return breakdown(d.breakdown)
 if('art'in d)return artEditor()
 if('card'in d)return exportCard().catch(e=>$('notice').textContent=e.message)
 if(d.profile)return activate(d.profile)
 if(d.char){selection[state.pid]=profiles[state.pid].chars[d.char].id;return render()}
 if(d.open){const [pid,id]=d.open.split(':');selection[pid]=id;return activate(pid)}
 if('save'in d){if(mode==='dps'&&state.pinned.some(k=>!result(build(k))))return $('notice').textContent='Wait for all simulations to finish before exporting.';$('notice').textContent='';return exportBoard()}
 if('info'in d)return gearHelp()
 if('weights'in d)return weights()
 if('home'in d)return $('home').click()
 if('board'in d)return $('compare').click()
 if('new'in d){$('notice').textContent='';$('uid').value='';$('game').value=profiles[state.pid]?.game==='hsr'?'gi':'hsr';$('uid').focus();return}
 if('refresh'in d){sims.clear();activate(state.pid);return profiles[state.pid].session?importRoster():load()}
 if(d.pin){
 state.pinned=state.pinned.includes(d.pin)?state.pinned.filter(k=>k!==d.pin):[...state.pinned,d.pin]
 }
 if('remove'in d&&confirm('Remove this profile, local roster and saved comparisons from this '+(gameData?.hosted?'browser':'Mac')+'?')){
 const id=state.pid
 post('/forget/'+profiles[id].game+'/'+profiles[id].uid,{}).catch(e=>$('notice').textContent=e.message)
 releaseImport(id)
 for(const map of [state.edits,state.teams,state.leads,state.speed])for(const key of Object.keys(map||{}))if(key.startsWith(id+':'))delete map[key]
 sims.clear()
 delete profiles[id];delete selection[id];delete state.studyIds?.[id];delete state.autoBoards?.[id]
 for(const k in prefs)if(k.startsWith(id+':'))delete prefs[k]
 state.pinned=state.pinned.filter(k=>!k.startsWith(id+':'))
 state.pid=Object.keys(profiles)[0]
 if(state.pid)return activate(state.pid)
 $('uid').value=''
 }
 render()
}
async function restore(){
 for(const [id,p] of Object.entries(profiles)){
  if(p.game!=='gi'&&p.chars.every(c=>c.origin&&c.member))continue
  const fresh=await fetch('/saved/'+p.game+'/'+p.uid).then(r=>r.json()).catch(()=>null)
  if(fresh?.chars?.length&&profiles[id]===p)profiles[id]=fresh
 }
 prunePins()
 if(state.pid)activate(state.pid)
}
// Open a profile from a link: /?game=gi&uid=123456789&char=Raiden%20Shogun
const query=new URLSearchParams(location.search)
if(/^[0-9]{9,10}$/.test(query.get('uid')||'')){
 $('game').value=query.get('game')==='gi'?'gi':'hsr';$('uid').value=query.get('uid')
 load().then(()=>{
  const p=profiles[$('game').value+$('uid').value],c=p?.chars.find(x=>x.name===query.get('char'))
  if(c){selection[state.pid]=c.id;render()}
 })
}else if(state.pid)restore()
else render()
async function exportBoard(){
 const list=ranking()
 const cols=Math.min(list.length,3),rows=Math.ceil(list.length/cols)
 const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d')
 const scale=Math.min(2,8000/(120+rows*730))
 canvas.width=(cols*360+24)*scale;canvas.height=(120+rows*730)*scale
 ctx.scale(scale,scale)
 ctx.fillStyle='#182339';ctx.fillRect(0,0,canvas.width/scale,canvas.height/scale)
 function text(value,x,y,size=16,color='#f3f6ff',align='left',width=300){
 ctx.font=(size>=20?'600 ':'')+size+'px system-ui';ctx.fillStyle=color;ctx.textAlign=align;ctx.fillText(value,x,y,width)
 }
 text('BuildVerse',24,43,25)
 text(mode==='dps'?'DPS benchmark':'Substat comparison',cols*360,42,16,'#bdcee8','right')
 const icons=await Promise.all(list.map(async b=>{
 const icon=new Image();icon.src='/img/'+b.c.icon
 try{await icon.decode();return icon}catch{return null}
 }))
 list.forEach((b,i)=>{
 ctx.save();ctx.translate(24+i%cols*360,70+Math.floor(i/cols)*730)
 const grad=ctx.createLinearGradient(0,0,0,706)
 grad.addColorStop(0,'#343e7e');grad.addColorStop(1,'#1e3050')
 ctx.fillStyle=grad;ctx.beginPath();ctx.roundRect(0,0,336,706,12);ctx.fill()
 if(icons[i])ctx.drawImage(icons[i],12,14,84,84)
 text(b.c.name,106,50,22,'white','left',215)
 text(games[b.p.game]+' · Lv'+b.c.lv+' · '+loadout(b).rank+' · '+(loadout(b).weapon?.[2]||'—'),106,77,14)
 text(b.p.name+' · '+loadout(b).name,168,122,17,'#c6d8fa','center')
 if(mode==='dps'){
 const s=result(b)
 if(s?.score==null){text('Unranked',168,180,20,'white','center');text(s?.unranked||s?.error||'Unavailable',168,220,14,'white','center');ctx.restore();return}
 text(fmt(s.score)+'% · '+(s.grade==='?'?'Below F':s.grade),168,176,23,'#ffbc74','center')
 const lines=b.p.game==='hsr'?['Fribbels · '+fmt(s.score)+'% · '+s.grade,'Combo DMG · '+short(s.damage),'Benchmark · '+short(s.benchmark),...s.team.map(t=>t.name+' E'+t.characterEidolon+' S'+t.lightConeSuperimposition),...s.rotation.map(t=>t.actionType+' · '+num(t.damage))]:['Rotation · '+s.choice,'Personal DPS · '+num(s.actual.damage),'Reference DPS · '+num(s.reference.damage),'Team DPS · '+num(s.actual.teamDamage),'95% range · '+rangeText(s),...s.team.map(pretty)]
 lines.forEach((v,j)=>text(v,168,225+38*j,16,'white','center'))
 }else{
 text(b.total==null?'Unscored':fmt(b.total)+'% · '+grade(b.total),168,170,28,'#ffbc74','center')
 slots[b.p.game].forEach((k,j)=>{
 text(k,22,218+j*32);text(b.c.gear[j]?scoreText(b.scores[j],b.ratings[j]):'Empty',314,218+j*32,16,'white','right')
 })
 text(b.label+' weights' + (b.p.game==='hsr'?' · SPD '+Math.round(100*(b.weights.SPD||0))+'%':''),22,425,18,'#ffcf97')
 Object.entries(b.weights).filter(x=>x[1]).forEach(([k,v],j)=>{
 text(k,22,459+j*26);text(v,314,459+j*26,16,'white','right')
 })
 }
 ctx.restore()
 })
 text(mode==='dps'?'Shared thresholds · Genshin scores are estimates.':'Weighted gear substats only',24,rows*730+92,13,'#bacbe9','left',cols*360-24)
 modal('<h2>Comparison image</h2><p>Save the image below or use the download link.</p><img alt="Comparison preview" style="width:100%"><a download="BuildVerse.png">Download PNG</a>')
 const url=canvas.toDataURL()
 $('modal').querySelector('img').src=url
 $('modal').querySelector('a').href=url
}
library.then(()=>{if(state.pid)render()})

let gameData
const library=fetch('/catalog').then(r=>r.json()).then(data=>gameData=data)
async function post(path,payload){
 const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 if(!response.ok)throw Error('The local server could not process the request.')
 const data=await response.json()
 if(data.error)throw Error(data.error)
 return data
}
async function importRoster(){
 const game=$('game').value,uid=$('uid').value,pid=game+uid
 if(!/^\d{9,10}$/.test(uid)){ $('notice').textContent='Enter the UID this export belongs to first.';$('uid').focus();return }
 modal(`<h2>Import equipped builds</h2><p>${games[game]} · ${uid}</p><p>Choose a ${game==='hsr'?'Fribbels optimizer save':'Genshin Open Object Description (GOOD) export'} in JSON format. Matching characters will update. Other saved characters stay in your roster.</p><p>Only import your own export or one shared with permission. Processing stays on this Mac. Unequipped inventory is excluded.</p><input type="file" id="file" accept=".json,application/json"><p id="report"></p><button class="blue" id="readFile">Import file</button>`)
 $('readFile').onclick=async()=>{
 try{
 const file=$('file').files[0]
 if(!file)throw Error('Choose a JSON file first.')
 if(file.size>32000000)throw Error('The file exceeds 32 MB.')
 const data=JSON.parse(await file.text())
 $('readFile').disabled=true
 const p=await post('/import/'+game+'/'+uid,data)
 profiles[pid]=p
 selection[pid]=p.chars[0].id
 sims.clear();dialog.close();activate(pid)
 $('notice').textContent='Imported '+p.report.loaded+' of '+p.report.total+' characters · '+p.chars.filter(c=>c.origin==='File'&&Object.keys(c.gear).length===slots[game].length&&c.weapon).length+' complete file builds.'
 }catch(e){$('report').textContent=e.message;$('readFile').disabled=false}
 }
}
function actionsFor(){
 return '2 skill, burst; 3 skill, burst; 4 skill, burst; 1 skill, burst, attack:4'
}
function compatibleRotation(options,rows){
 const units=new Set(rows.map(m=>m.unit))
 if(units.size!==4)return
 return options?.find(o=>o.id!=='manual'&&o.team?.length===4&&o.team.every(k=>units.has(k))&&
  rows.every(r=>r.rank>=(o.requirements?.[r.unit]??0)))
}
async function teamEditor(b){
 const s=separateTeam(b)?teamResult(b):result(b),hsr=b.p.game==='hsr',cat=(await library)[b.p.game],edit=state.edits?.[b.key]
 const owned=Object.values(s?.account||Object.fromEntries(b.p.chars.filter(c=>c.member).map(c=>[c.id,c.member])))
 const account=k=>owned.find(m=>m.unit===k)
 const lead=b.c.member||s?.account?.[b.c.id]||s?.members?.[0]
 if(!lead){$('notice').textContent='Refresh your UID to load this build.';return}
 const members=s?.members||s?.actual?.members||[lead,...owned.filter(m=>m.unit!==lead.unit).slice(0,3)]
 const initial=[members.find(m=>m.unit===lead.unit)||lead,...members.filter(m=>m.unit!==lead.unit)]
 const rows=structuredClone(edit?.members||initial)
 if(!edit&&!hsr&&state.leads?.[b.key])rows[0]=structuredClone(state.leads[b.key])
 if(!edit&&!s?.actual&&!s?.members)for(const r of rows)r.owned=true
 while(rows.length<4)rows.push({unit:'',weapon:'',rank:0,refine:1,level:90})
 const prefix=hsr?'E':'C',ref=hsr?'S':'R'
 let manual=!!edit?.actions||!s?.actual,script=edit?.actions||actionsFor()
 function options(data,selected,filter=()=>true){
 const values=Object.entries(data).filter(([id,x])=>filter(x,id)).sort((a,b)=>a[1].name.localeCompare(b[1].name))
 const inRoster=id=>data===cat.units?account(id):owned.some(m=>m.weapon===id)
 const section=list=>list.map(([id,x])=>`<option value="${id}" ${id===selected?'selected':''}>${esc(x.name)}</option>`).join('')
 const local=section(values.filter(([id])=>inRoster(id)))
 return (local?'<optgroup label="In this roster">'+local+'</optgroup>':'')+'<optgroup label="Other options">'+section(values.filter(([id])=>!inRoster(id)))+'</optgroup>'
 }
 function numbers(n,a,z,label){
 return Array.from({length:z-a+1},(_,j)=>`<option value="${j+a}" ${n===j+a?'selected':''}>${label}${j+a}</option>`).join('')
 }
 const portrait=x=>x?`<img src="${esc(x.icon)}" alt="" onerror="this.style.visibility='hidden'">`:'<span></span>'
 function draw(){
 $('modal').innerHTML=`<h2>Team setup</h2><p>Changes apply to the simulator. Your imported builds stay intact.${hsr?'':' The lead’s weapon and constellation affect both scores. Teammates and actions affect the team preview only.'}</p>
 <div class="groupTools"><button id="useAll">Use account builds</button><button id="resetTeam">Restore preset</button></div>
 ${rows.map((r,i)=>{
 const unit=cat.units[r.unit],w=cat.weapons[r.weapon],own=account(r.unit)
 return `<div class="editrow" data-row="${i}">
 <div class="edithead"><strong>${i?'Teammate '+i:'Main character'}</strong><button data-original="${i}" ${own?.weapon?'':'disabled'}>${own?.weapon?'Load '+prefix+own.rank+' · '+ref+own.refine:'Not in roster'}</button></div>
 <div class="editline">${portrait(unit)}<select data-value="unit" aria-label="Character ${i+1}" ${i?'':'disabled'}><option value="">Select character</option>${options(cat.units,r.unit)}</select>
 <select data-value="rank" aria-label="${hsr?'Eidolon':'Constellation'} ${i+1}">${numbers(r.rank,0,6,prefix)}</select></div>
 <div class="editline">${portrait(w)}<select data-value="weapon" aria-label="${hsr?'Light cone':'Weapon'} ${i+1}"><option value="">Choose equipment</option>${options(cat.weapons,r.weapon,x=>x.kind===unit?.kind)}</select>
 <select data-value="refine" aria-label="Rank ${i+1}">${numbers(r.refine,1,5,ref)}</select></div>
 ${hsr?'':`<label class="level">Weapon level <input type="number" min="1" max="90" data-value="level" value="${r.level||90}"></label>`}
 <small>${!hsr&&i?(r.owned?'Account artifacts and talents':manual?'Sample build for this character':'Preset artifacts and talents'):i?'Fribbels teammate assumptions':'Imported gear'}${own?.talents?.length&&(!i||r.owned)?' · '+(hsr?'Traces ':'Talents ')+own.talents.join(' / '):''}</small></div>`
 }).join('')}
 ${hsr?'<p>Fribbels uses max-level characters, traces and light cones. Teammate relic stats follow its combat model.</p>':`<label class="manual"><input type="checkbox" id="manual" ${manual?'checked':''}> Custom 90-second rotation · unranked preview</label>${manual?`<p>Use 1 for the lead and 2–4 for teammates. Separate steps with semicolons. Adjust the sample sequence to suit this team. The script repeats against one level 100 target.</p><textarea id="actions" maxlength="500">${esc(script)}</textarea>`:'<p>Uses the selected gcsim rotation. Swapping characters starts a custom action sequence.</p>'}`}
 ${!hsr&&manual&&compatibleRotation(s?.options,rows)?'<button id="useRotation">Simulate with matching preset rotation</button>':''}
 <div class="applybar"><span id="editError"></span><button class="blue" id="applyTeam">Simulate team</button></div>`
 }
 function use(i){
 const original=account(rows[i].unit)
 if(original?.weapon)rows[i]={...original,owned:true}
 }
 modal('');dialog.classList.add('wide');draw()
 $('modal').onchange=e=>{
 const el=e.target,k=el.dataset.value
 if(el.id==='manual'){manual=el.checked;draw();return}
 if(!k)return
 const i=+el.closest('[data-row]').dataset.row,r=rows[i]
 r[k]=['unit','weapon'].includes(k)?el.value:+el.value
 if(k==='unit'){
 Object.assign(r,{rank:0,weapon:'',refine:1,owned:false,level:90});use(i);if(!hsr)manual=true
 }
 if(k==='weapon'){
 const matching=owned.find(m=>m.unit===r.unit&&m.weapon===r.weapon)||owned.find(m=>m.weapon===r.weapon)
 r.refine=matching?.refine||1;r.level=matching?.level||90
 }
 if(k==='level'){r.level=Math.max(1,Math.min(90,Math.round(r.level)));return}
 draw()
 }
 $('modal').oninput=e=>{if(e.target.id==='actions')script=e.target.value}
 $('modal').onclick=e=>{
 const el=e.target.closest('button');if(!el)return
 if(el.dataset.original!==undefined){use(+el.dataset.original);draw()}
 if(el.id==='useAll'){rows.forEach((_,i)=>use(i));draw()}
 if(el.id==='resetTeam'){delete state.edits?.[b.key];delete state.leads?.[b.key];delete state.teams?.[b.key];dialog.close();render()}
 if(el.id==='applyTeam'||el.id==='useRotation'){
 const match=el.id==='useRotation'?compatibleRotation(s?.options,rows):null
 if(rows.some(r=>!r.unit||!r.weapon))return $('editError').textContent='Fill all four slots.'
 if(new Set(rows.map(r=>r.unit.replace(/b1$/,''))).size!==4)return $('editError').textContent='Choose four distinct characters.'
 if(!hsr&&!manual&&rows.some((r,i)=>initial[i]?.unit!==r.unit))return $('editError').textContent='Choose a custom rotation for these teammates.'
 if(!hsr&&manual&&!match&&!script.trim())return $('editError').textContent='Add a rotation.'
 mode='dps';state.edits??={};state.teams??={}
 if(s?.choice)state.teams[b.key]=s.choice
 if(match){
 state.teams[b.key]=match.id
 const teammates=match.team.filter(k=>k!==lead.unit).map(k=>rows.find(r=>r.unit===k))
 state.edits[b.key]={members:[rows[0],...teammates],actions:''}
 }else state.edits[b.key]={members:rows,actions:!hsr&&manual?script:''}
 dialog.close();render()
 }
 }
}
async function explain(){
 const {grades}=await library
 modal(`<h2>DPS benchmark</h2><p>Each character is measured against three builds in the same scenario. Scores interpolate from the baseline to the benchmark and then to the ceiling.</p>
 <p>Star Rail uses the Fribbels engine. Genshin ranks your lead with a fixed default preset. The selected team score compares your build and its references in your chosen rotation. Genshin uses gcsim with five artifacts, a fixed team and a search over main stats and legal substat allocations. The 100% reference uses KQM average five-star rolls. A character can contribute little team damage and still beat their own reference. Check field time, burst counts and stat gains in Simulation details.</p>
 <div class="scale">${grades.map(([n,k])=>'<span><b>'+k+'</b> '+n+'%</span>').join('')}</div>
 <p>Below 40% Fribbels returns “?”. Grades measure relative performance. They do not establish equal farming time or player percentiles. Genshin estimates can vary with sampling and rotation choice.</p><button id="gearHelp">About substat scores</button>`)
 $('gearHelp').onclick=()=>{dialog.close();gearHelp()}
}

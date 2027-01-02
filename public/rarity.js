// One observation per peer. Do not extrapolate beyond observed tails.
function peerRank(score, scores){
 const below=scores.filter(v=>v<score).length, above=scores.filter(v=>v>score).length
 if(scores.length<100||Math.min(below,above)<5)return null
 return (below+(scores.length-below-above)/2)/scores.length
}
function matchedScore(p,scores){
 if(p==null||scores.length<100)return null
 const sorted=[...scores].sort((a,b)=>a-b)
 const pos=p*sorted.length-.5,i=Math.floor(pos)
 if(i<4||i>=sorted.length-5)return null
 const score=sorted[i]+(pos-i)*(sorted[i+1]-sorted[i])
 return peerRank(score,scores)==null?null:score
}
function matchedBand(p,n,scores){
 if(p==null||n<100||scores.length<100)return null
 // Widen for independent empirical CDF error in both samples.
 const margin=1.96*Math.sqrt(p*(1-p)*(1/n+1/scores.length))
 const band=[p-margin,p+margin].map(q=>matchedScore(q,scores))
 return band.includes(null)?null:band
}
function cohortKey(c){
 const m=c.member
 return JSON.stringify([c.id,String(c.lv),m.unit,m.rank,m.weapon,m.refine,m.level,m.talents,c.weapon?.slice(2)])
}
// Only statistics for the default rotation. No UIDs, player names or gear.
const studyVersion='BuildVerse-default-0.7'
function validateSample(row){
 const {version,id,game,group,rotation,score}=row||{}
 if(version!==studyVersion||!['hsr','gi'].includes(game)||typeof id!=='string'||!/^[a-f0-9-]{36}$/.test(id)||
    typeof group!=='string'||group.length>300||typeof rotation!=='string'||!/^[a-zA-Z0-9_-]{1,100}$/.test(rotation)||
    !Number.isFinite(score)||score<0||score>200)throw Error('Invalid or incompatible score file.')
 const keys=JSON.parse(group)
 if(!Array.isArray(keys)||keys.length!==9||!Array.isArray(keys[7])||!Array.isArray(keys[8])||
    !keys.flat().every(v=>typeof v==='number'||typeof v==='string'&&/^[A-Za-z0-9_-]{1,48}$/.test(v)))throw Error('Invalid build metadata.')
 return {version,id,game,group,rotation,score}
}
function studyId(b){
 state.studyIds??={}
 const pid=b.p.game+b.p.uid
 if(!state.studyIds[pid]){state.studyIds[pid]=crypto.randomUUID();save()}
 return state.studyIds[pid]
}
function sample(b,data){
 if(!Number.isFinite(data.score))return null
 return validateSample({version:studyVersion,id:studyId(b),game:b.p.game,group:cohortKey(b.c),
   rotation:data.choice,score:+data.score.toFixed(4)})
}
function peersFor(target,records){
 const seen=new Map()
 for(const r of records)if(r.id!==target.id&&r.version===target.version&&r.game===target.game&&r.group===target.group&&r.rotation===target.rotation)seen.set(r.id,r.score)
 return [...seen.values()]
}
function sampleRange(p,n){
 // Wilson interval for the within-sample fraction. Midranks split ties.
 const z=1.96,v=z*z/n,c=(p+v/2)/(1+v),d=z*Math.sqrt((p*(1-p)+v/4)/n)/(1+v)
 return [Math.max(0,c-d),Math.min(1,c+d)]
}
function readPool(){return JSON.parse(localStorage.getItem('bv-peer-v1')||'[]').filter(r=>r?.version===studyVersion).map(validateSample)}
function mergePool(rows){
 const unique=new Map()
 for(const row of rows){
  const r=validateSample(row)
  unique.set(JSON.stringify([r.game,r.id,JSON.parse(r.group)[2]]),r)
 }
 return [...unique.values()]
}
const prettyCount=n=>Number(n.toPrecision(2)).toLocaleString('en-US',{maximumFractionDigits:0})
function farmView(b,data,i){
 const {expected,near,pieces,weights}=data.farm
 const rows=pieces.map((p,j)=>{
  const gear=b.c.gear[j],main=gear?.[3][0]
  return '<tr><td>'+slots[b.p.game][j]+'<br><small>'+esc(main||'Empty')+'</small></td><td>'+(p?(100*p.main).toFixed(1)+'%':'—')+'</td><td>'+
    (p?.perSlot?'1 in '+prettyCount(1/p.perSlot):'—')+'</td></tr>'
 }).join('')
 const rating=data.score==null?'Unranked · '+esc(data.reason||'No DPS result'):fmt(data.score)+'% DPS benchmark'
 return '<div class="farmcard"><h3>'+esc(b.c.name)+'</h3>'+rating+
  '<h2 class="gold">'+(expected?'~'+prettyCount(expected)+' drops':'Partial estimate')+'</h2>'+
  '<small>Modeled five-star drops to match every slot, any set</small>'+
  (near?'<p>At 95% of each piece’s value · ~'+prettyCount(near)+' drops</p>':'')+
  '<table class="timing"><thead><tr><th>Slot</th><th>Main stat</th><th>Match per slot</th></tr></thead><tbody>'+rows+'</tbody></table>'+
  '<details><summary>Automatic stat weights</summary>'+Object.entries(weights).filter(([k,v])=>v&&!['HP','ATK','DEF'].includes(k)).map(([k,v])=>esc(k)+' × '+v).join(' · ')+'</details>'+
  (data.warnings?.length?'<p class="warn">Simulation flags · '+data.warnings.map(esc).join(', ')+'</p>':'')+
  '<p id="rank'+i+'"></p>'+(Number.isFinite(data.score)?'<button id="share'+i+'">Export this score</button>':'')+'</div>'
}
function openRarity(){
 const gamesList=['hsr','gi']
 const rosters=gamesList.map(game=>Object.entries(profiles).filter(([,p])=>p.game===game)
  .flatMap(([id,p])=>p.chars.filter(c=>c.origin==='UID'&&c.member?.weapon&&Object.keys(c.gear).length===slots[game].length)
  .map(c=>({c,p,pid:id,key:id+':'+c.id}))))
 dialog.classList.add('wide')
 modal('<h2>Farming & player rarity</h2><p>Default teams and automatic weights. Choose one or both public builds. Edits are ignored.</p><div class="farmgrid">'+
 rosters.map((list,i)=>'<label>'+games[gamesList[i]]+'<select id="peer'+i+'"><option value="">Skip this game</option>'+
 list.map(({c,p},j)=>'<option value="'+j+'" '+(j===Math.max(0,list.findIndex(b=>state.pinned.includes(b.key)))?'selected':'')+'>'+esc(c.name+' '+c.rank+' · '+p.name)+'</option>').join('')+'</select></label>').join('')+
 '</div><button id="fetchBoards">Check leaderboards</button><small id="boardConsent"></small><div id="liveBoards"></div><button class="blue" id="measure">Estimate farming</button> <span id="peerCount"></span><p id="farmStatus" role="status"></p><div id="farmResults" class="farmgrid"></div>'+
 '<p>“Match per slot” is conditional on already getting that slot. Each match needs the same main stat and at least the current weighted substat value after full leveling. Any set counts. Missing odds mean unsupported gear. These model estimates exclude crafting, rerolls and leveling cost. They are not days played or player percentiles.</p>'+
 '<details><summary>Data and assumptions</summary><p>Based on <a href="https://www.reddit.com/r/Genshin_Impact/comments/ks3lz8" target="_blank">Acheron-X and volunteers</a> (1,747 five-star artifacts) and <a href="https://mrpokke.wordpress.com/2023/08/25/relic-probabilities/" target="_blank">MrPokke’s community study</a> (8,486 substat lines). Historical observations, fitted weights and equal upgrade odds. Rare tails are especially sensitive. Cavern and planar pools are farmed separately. <a target="_blank" href="https://github.com/Kshrugal/BuildVerse/blob/main/CALIBRATION.md">Method</a></p></details>'+
 '<h3>Optional local score pool</h3><p>Leaderboard lookup needs no peer files. To compare BuildVerse scores separately, import files from trusted friends. One default score per contributor and character. Only ranked builds with matching level, character, talents, weapon, unlocks and rotation count. At least 100 peers and five in each tail are needed. These are opt-in sample ranks only.</p>'+
 '<input type="file" id="peerFile" multiple accept=".json"><button id="clearPeers">Clear imported scores</button><p id="poolStatus" role="status"></p>')
 const inputs=gamesList.map((_,i)=>$('peer'+i)),btn=$('measure'),out=$('farmResults'),status=$('farmStatus'),poolStatus=$('poolStatus')
 const active=()=>dialog.open&&$('measure')===btn
 $('fetchBoards').onclick=()=>showBoards($('liveBoards'),rosters.map((list,i)=>list[inputs[i].value]).filter(Boolean))
 function reset(){
  $('liveBoards').innerHTML=''
  $('fetchBoards').disabled=inputs.every(el=>el.value==='')
  $('boardConsent').textContent=inputs[1].value===''?'Fribbels matches your UID locally.':'Checking sends the selected Genshin UID to Akasha. Fribbels matches locally.'
  out.innerHTML=''
  status.textContent=''
  btn.disabled=inputs.every(el=>el.value==='')
  $('peerCount').textContent=readPool().length+' imported scores'
  if(btn.disabled)status.textContent='Import a complete public UID build to begin.'
 }
 inputs.forEach(el=>el.onchange=reset)
 reset()
 $('peerFile').onchange=async e=>{
  try{
   const files=[...e.target.files]
   if(files.length>500||files.some(f=>f.size>4096))throw Error('Select up to 500 individual BuildVerse score files.')
   const rows=await Promise.all(files.map(async f=>validateSample(JSON.parse(await f.text()))))
   if(!active())return
   const old=readPool(),next=mergePool([...old,...rows])
   localStorage.setItem('bv-peer-v1',JSON.stringify(next))
   poolStatus.textContent=(next.length-old.length)+' added. Repeat files replace the previous contribution.'
   reset()
  }catch(e){poolStatus.textContent=e.message}
  finally{e.target.value=''}
 }
 $('clearPeers').onclick=()=>{
  if(!confirm('Remove all imported score files from this browser?'))return
  localStorage.removeItem('bv-peer-v1');poolStatus.textContent='Imported scores cleared.';reset()
 }
 async function run(b,targetDrops){
  const d=await post('/farm/'+b.p.game+'/'+b.p.uid,{cid:b.c.id,targetDrops})
  if(cohortKey(d.character)!==cohortKey(b.c)||JSON.stringify(d.character.gear)!==JSON.stringify(b.c.gear))throw Error('Refresh this UID before comparing.')
  return d
 }
 btn.onclick=async()=>{
  const controls=[btn,...inputs,$('peerFile'),$('clearPeers')]
  controls.forEach(e=>e.disabled=true)
  out.innerHTML=''
  const results=[]
  try{
   const pool=readPool()
   let source
   for(const [i,list] of rosters.entries()){
    const b=list[inputs[i].value]
    if(!b)continue
    status.textContent='Simulating '+b.c.name+' with the default team…'
    try{
     const d=await run(b,source?.farm.expected)
     if(i===0)source=d
     if(!active())return
     out.insertAdjacentHTML('beforeend',farmView(b,d,i))
     if(i===1&&source?.farm.expected&&d.farm.expected){
      const m=d.farm.match
      const msg=m?'Scaling each '+esc(b.c.name)+' artifact’s weighted substat target to about '+(100*m.fraction).toFixed(1)+'% of its current value crosses the '+esc(source.character.name)+' drop budget. The model jumps from ~'+prettyCount(m.lower)+' to ~'+prettyCount(m.upper)+' drops.':'No attainable crossing for these main stats and weighted substats.'
      out.insertAdjacentHTML('beforeend','<div class="farmcard" style="grid-column:1/-1"><h3>Equal expected drops</h3>'+msg+'<p>Same main stats, any set. This compares five-star drops only. Resin, power, crafting and player rarity are excluded. DPS grades stay unchanged.</p></div>')
     }
     const row=sample(b,d)
     if(!row)continue
     $('share'+i).onclick=()=>{
      if(!confirm('Share only your own score or one you have permission to export. The file contains build metadata, rotation, score and a reusable random contributor ID. No UID, name or gear is included. Save locally?'))return
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob([JSON.stringify(row)],{type:'application/json'}))
      a.download='BuildVerse-'+row.game+'-'+b.c.member.unit+'-'+row.id.slice(0,8)+'.json'
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
     }
     const records=[...pool]
     const local=list.filter(x=>x.p.uid!==b.p.uid&&cohortKey(x.c)===row.group)
     for(const [j,x] of local.entries()){
      if(!active())return
      status.textContent='Checking local peers '+(j+1)+' / '+local.length
      try{const r=sample(x,await run(x));if(r)records.push(r)}catch{}
     }
     if(!active())return
     const scores=peersFor(row,records),p=peerRank(row.score,scores)
     const el=$('rank'+i)
     el.textContent=scores.length+' matched peers · '
     if(p==null)el.textContent+='Insufficient data'
     else{
      const [lo,hi]=sampleRange(p,scores.length)
      el.textContent+='Top '+fmt(100*(1-p))+'% (approx. 95% range '+fmt(100*(1-hi))+'–'+fmt(100*(1-lo))+'%)'
     }
     results.push({scores,p,el,b})
    }catch(e){if(active())out.insertAdjacentHTML('beforeend','<p>'+esc(b.c.name+' · '+e.message)+'</p>')}
   }
   if(results.length===2&&results.every(r=>r.p!=null))for(const a of results){
    const other=results.find(r=>a!==r),eq=matchedScore(a.p,other.scores)
    const band=matchedBand(a.p,a.scores.length,other.scores)
    if(eq!=null&&band)a.el.textContent+=' · Estimated '+other.b.c.name+' score at that sample percentile ≈ '+fmt(eq)+'% (rough range '+fmt(band[0])+'–'+fmt(band[1])+'%)'
    else a.el.textContent+=' · Insufficient tail data for a cross-game match'
   }
   status.textContent=''
  }finally{controls.forEach(e=>e.disabled=false)}
 }
}
if(typeof module!=='undefined')module.exports={matchedBand,peerRank,matchedScore,cohortKey,validateSample,mergePool,peersFor,sampleRange,studyVersion}

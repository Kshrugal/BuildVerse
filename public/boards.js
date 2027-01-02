// Source ranks are displayed separately from the simulator and local peers.
function autoBoard(b){return !!state.autoBoards?.[b.pid]}
function boardButton(b){
 if(b.c.origin!=='UID')return ''
 const title=b.p.game==='hsr'?'Fribbels ranks':autoBoard(b)?'Akasha ranks':'Akasha ranks · send UID'
 return '<button data-live="'+esc(b.key)+'">'+title+'</button>'+(autoBoard(b)?'<small class="rankPreview" data-preview="'+esc(b.key)+'">Checking ranks…</small>':'')
}
const rankCache=new Map()
function fetchBoard(b,payload){
 const url='/boards/'+b.p.game+'/'+b.p.uid
 const old=rankCache.get(b.key)
 if(!payload&&old&&Date.now()<old.until)return old.request
 if(payload)clearRanks(b.pid)
 const entry={until:Date.now()+300000}
 entry.request=post(url,{cid:b.c.id,payload}).catch(err=>{
  entry.until=Date.now()+30000
  throw err
 })
 rankCache.set(b.key,entry)
 return entry.request
}
function clearRanks(pid){
 for(const k of rankCache.keys())if(k.startsWith(pid+':'))rankCache.delete(k)
}
function updateRankPreviews(){
 for(const el of $('screen').querySelectorAll('[data-preview]')){
  const b=build(el.dataset.preview)
  fetchBoard(b).then(d=>{
   const hsr=b.p.game==='hsr'
   const rows=d.boards.map(r=>hsr?r.mine&&{...r.mine,total:r.total}:r).filter(Boolean)
   const best=rows.sort((a,b)=>a.rank/a.total-b.rank/b.total)[0]
   if(!best){el.textContent=d.boards.length?'Outside published list or absent':'No published rank';return}
   el.innerHTML=(d.stale?'Saved · ':'')+'Best listed '+(best.approx?'≈ ':'')+sourceRank(best.rank,best.total)
  }).catch(()=>el.textContent='Check source for access')
 }
}
function sourceRank(rank,total){
 const pct=100*rank/total
 return '#'+num(rank)+' / '+num(total)+' · Top '+(pct<.01?'&lt;0.01':pct.toFixed(2))+'%'
}
function boardResults(data,hsr){
 const stamp=hsr?data.generated:new Date(data.at*1000).toLocaleString()
 const info='<small>'+(data.stale?'Offline · saved result · ':'')+(hsr?'Published ':data.manual?'Loaded file ':'Fetched ')+esc(stamp)+'</small>'
 if(!data.boards.length)return info+'<p>No published entry for this character.</p>'
 if(hsr){
  const listed=data.boards.some(r=>r.mine)
  return info+(listed?'':'<p>UID not listed. Exact rank unavailable.</p>')+
   data.boards.map(r=>'<div class="sourceRow"><b>'+esc(r.mode.toUpperCase())+' · '+esc(r.team.join(' / '))+'</b>'+
    (r.mine?'<p class="gold">'+sourceRank(r.mine.rank,r.total)+' · '+fmt(r.mine.score)+'%</p>':'')+
    '<p>'+num(r.published)+' published / '+num(r.total)+' scored</p>'+
    (r.published?'<small>Leader '+fmt(r.first)+'%'+r.milestones.map(([rank,value])=>' · #'+rank+' '+fmt(value)+'%').join('')+' · Last published '+fmt(r.cutoff)+'%</small>':'')+'</div>').join('')+
   '<small>Fribbels publishes up to '+num(data.depth)+' entries per team at 150% or higher. Scored entries are a selected pool. An absent UID has no known percentile.</small>'
 }
 return info+data.boards.map(r=>'<div class="sourceRow"><b>'+esc(r.name)+'</b><br><small>'+esc([r.variant,r.weapon,r.refine?'R'+r.refine:''].filter(Boolean).join(' · '))+'</small>'+
  '<p class="gold">'+(r.approx?'Approx. ':'')+sourceRank(r.rank,r.total)+'</p><a target="_blank" rel="noopener noreferrer" href="https://akasha.cv/leaderboards/'+r.code+'/'+encodeURIComponent(r.variantId)+'">'+(r.result==null?'Open category':'Result '+num(r.result))+' ↗</a></div>').join('')
}
async function mountBoard(box,b){
 const {p,c}=b,hsr=p.game==='hsr'
 box.innerHTML='<h3>'+esc(c.name)+' · '+(hsr?'Fribbels':'Akasha')+'</h3><div class="sourceResults" role="status">Checking public results…</div>'+
  (hsr?'<p><a href="https://fribbels.github.io/hsr-optimizer#leaderboard" target="_blank" rel="noopener noreferrer">View Fribbels ↗</a></p>':
  '<p><a target="_blank" rel="noopener noreferrer" href="https://akasha.cv/profile/'+encodeURIComponent(p.uid)+'">View Akasha profile ↗</a></p>'+
  '<details><summary>Load one Akasha profile manually</summary><p>Open <a target="_blank" rel="noopener noreferrer" href="https://akasha.cv/api/getCalculationsForUser/'+encodeURIComponent(p.uid)+'">your calculations ↗</a> in a browser. If Akasha provides JSON, save it and choose it here. One file covers the entire profile. Avoid sharing this file, which includes the UID.</p><input type="file" accept=".json,application/json"></details>')
 const panel=box.querySelector('.sourceResults')
 async function load(payload){
  const data=await fetchBoard(b,payload)
  panel.innerHTML=boardResults(data,hsr)
 }
 try{await load()}catch(e){panel.textContent=e.message}
 if(!hsr)box.querySelector('input').onchange=async e=>{
  try{
   const f=e.target.files[0]
   if(!f)return
   if(f.size>8000000)throw Error('Select one profile JSON file under 8 MB.')
   const payload=JSON.parse(await f.text())
   if(!payload)throw Error('Select Akasha calculations JSON.')
   await load(payload)
   updateRankPreviews()
  }catch(err){panel.textContent=err instanceof SyntaxError?'Select JSON, not a saved web page.':err.message}
  finally{e.target.value=''}
 }
}
function showBoards(container,builds){
 container.innerHTML='<p>Source snapshots can differ from equipped gear. Ranks apply only within their own teams and categories. They do not change farming estimates or DPS scores.</p><div class="farmgrid"></div>'
 for(const b of builds){
  const box=document.createElement('div')
  box.className='farmcard sourceCard'
  container.lastElementChild.appendChild(box)
  mountBoard(box,b)
 }
}
function openBoards(b){
 modal('<h2>Leaderboard results</h2><label><input id="enableBoards" type="checkbox" '+(autoBoard(b)?'checked':'')+'> Auto-check this profile in Showcase and Compare</label><p>'+(b.p.game==='gi'?'Sends this profile’s UID to Akasha when the cache expires.':'Fribbels matches this UID locally.')+'</p><div id="liveBoards"></div>')
 $('enableBoards').onchange=e=>{
  state.autoBoards??={}
  if(e.target.checked)state.autoBoards[b.pid]=true
  else delete state.autoBoards[b.pid]
  render()
 }
 showBoards($('liveBoards'),[b])
}

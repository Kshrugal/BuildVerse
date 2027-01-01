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
function cohortKey(c){
 const m=c.member
 return JSON.stringify([c.id,String(c.lv),m.unit,m.rank,m.weapon,m.refine,m.level,m.talents,c.weapon?.slice(2)])
}
function openRarity(){
 const gamesList=['hsr','gi']
 const rosters=gamesList.map(game=>Object.entries(profiles).filter(([,p])=>p.game===game)
  .flatMap(([id,p])=>p.chars.filter(c=>c.origin==='UID'&&c.member?.weapon&&Object.keys(c.gear).length===slots[game].length)
  .map(c=>({c,p,key:id+':'+c.id}))))
 modal('<h2>Build rarity</h2><p>Compare public builds with all slots equipped. Uses imported gear and default teams. Local edits are ignored.</p>'+
 rosters.map((list,i)=>'<label>'+games[gamesList[i]]+'<select id="peer'+i+'">'+
 (list.length?list.map(({c,p,key},j)=>'<option value="'+j+'" '+(j===list.findIndex(b=>state.pinned.includes(b.key))?'selected':'')+'>'+esc(c.name+' '+c.rank+' · '+p.name+' · '+p.uid)+'</option>').join(''):'<option>Import a complete UID build</option>')+'</select></label>').join('')+
 '<div id="cohorts" aria-live="polite"></div><button class="blue" id="measure">Compare rarity</button><p>Each peer must be a different saved UID with the same character, level, talents, unlocks, weapon and refinement. Estimates require 100 scored peers per game and at least five in each tail. Showcase rarity cannot measure farming time.</p>')
 const btn=$('measure'),out=$('cohorts'),inputs=gamesList.map((_,i)=>$('peer'+i))
 function entries(){return rosters.map((list,i)=>{
  const target=list[inputs[i].value]
  const peers=list.filter(b=>target&&b.p.uid!==target.p.uid&&cohortKey(b.c)===cohortKey(target.c))
  return {target,peers}
 })}
 function counts(){
  btn.disabled=rosters.some(r=>!r.length)
  out.innerHTML=entries().map(({peers},i)=>'<div>'+games[gamesList[i]]+' · '+peers.length+' matching peers</div>').join('')
 }
 inputs.forEach(el=>el.onchange=counts)
 counts()
 btn.onclick=async()=>{
  btn.disabled=true
  inputs.forEach(el=>el.disabled=true)
  out.textContent='Running default simulations…'
  const active=()=>dialog.open&&$('measure')===btn
  async function run({p,c},choice=''){
   const data=await post('/simulate/'+p.game+'/'+p.uid,{cid:c.id,choice})
   if(cohortKey(data.character)!==cohortKey(c))throw Error('Refresh the UID before comparing.')
   const s=data.sim
   if(!Number.isFinite(s.score)||[s.actual,s.zero,s.reference,s.ceiling].some(a=>Object.keys(a?.warnings||{}).length))throw Error(s.error||s.unranked||'Simulation unavailable or rotation warnings detected.')
   return s
  }
  try{
   const rows=[]
   for(const {target,peers} of entries()){
    if(!active())return
    const sim=await run(target),scores=[]
    if(peers.length>=100)for(const b of peers){
     if(!active())return
     out.textContent='Scoring '+target.c.name+' · '+scores.length+' valid peers'
     try{scores.push((await run(b,target.p.game==='gi'?sim.choice:'')).score)}catch{}
    }
    rows.push({target,sim,scores,n:peers.length,p:peerRank(sim.score,scores)})
   }
   out.innerHTML=rows.map(({target,sim,scores,n,p},i)=>{
    const equivalent=matchedScore(p,rows[1-i].scores)
    return '<div><b>'+esc(target.c.name)+' · '+fmt(sim.score)+'%</b><br>'+ (n<100?n+' matching peers':scores.length+' scored of '+n)+
     (p==null?' · Insufficient data':' · Top '+fmt(100*(1-p))+'%')+
     (equivalent==null?'':'<br>Same rarity for '+esc(rows[1-i].target.c.name)+' ≈ '+fmt(equivalent)+'%')+'</div>'
   }).join('')
  }catch(e){out.textContent=e.message}
  finally{btn.disabled=false;inputs.forEach(el=>el.disabled=false)}
 }
}
if(typeof module!=='undefined')module.exports={peerRank,matchedScore,cohortKey}

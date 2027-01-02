// Grade parity audit. Compares piece grades and DPS benchmark grades between the games.
// 1. Simulated drops: random +20 artifacts and +15 relics rolled with each game's substat odds
//    and roll tiers, graded with the same weights, so grade rarity can be compared directly.
// 2. Real builds: the output of audit_parity.py (public Enka and Mihomo showcases).
// Usage: node audit_parity.js [builds.jsonl ...]
const fs=require('fs'),S=require('./public/score.js')
const pools={
 gi:{HP:6,ATK:6,DEF:6,'HP%':4,'ATK%':4,'DEF%':4,'Energy Recharge':4,'Elemental Mastery':4,'CRIT Rate':3,'CRIT DMG':3},
 hsr:{HP:10,ATK:10,DEF:10,'HP%':10,'ATK%':10,'DEF%':10,SPD:4,'CRIT Rate':6,'CRIT DMG':6,'Effect Hit Rate':8,'Effect RES':8,'Break Effect':8}}
const tiers={gi:[.7,.8,.9,1],hsr:[.8,.9,1]}
const profiles={
 'CRIT + ATK%':{gi:{'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75},hsr:{'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75}},
 'CRIT + ATK% + ER/SPD':{gi:{'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75,'Energy Recharge':.5},hsr:{'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75,SPD:1}},
 'CRIT only':{gi:{'CRIT Rate':1,'CRIT DMG':1},hsr:{'CRIT Rate':1,'CRIT DMG':1}}}
let seed=12345
const rand=()=>((seed=Math.imul(seed^seed>>>15,2246822519)+0x6D2B79F5|0)>>>0)/4294967296
function pick(pool,taken){
 const keys=Object.keys(pool).filter(k=>!taken.includes(k));let r=rand()*keys.reduce((a,k)=>a+pool[k],0)
 for(const k of keys)if((r-=pool[k])<0)return k
 return keys.at(-1)
}
const tier=g=>tiers[g][Math.floor(rand()*tiers[g].length)]
// One maxed five-star piece: 3 or 4 starting substats (1 in 5 start with 4), then 5 upgrades.
function drop(g,main){
 const subs=[],four=rand()<.2
 for(let i=0;i<4;i++)subs.push(pick(pools[g],[main,...subs]))
 const rolls=subs.map(()=>[tier(g)])
 for(let i=four?0:1;i<5;i++)rolls[Math.floor(rand()*4)].push(tier(g))
 return [0,0,0,[main],subs.map((k,i)=>[k,0,rolls[i].length,0,rolls[i].reduce((a,b)=>a+b,0)]),5]
}
const bands=[['S',50],['SS',60],['SSS',70],['WTF',80]]
const pct=(xs,f)=>(100*xs.filter(f).length/xs.length)
function simulated(n){
 const rows=[]
 for(const [name,p] of Object.entries(profiles))for(const g of ['hsr','gi']){
  const xs=[];for(let i=0;i<n;i++)xs.push(S.potential(g,drop(g,'HP'),p[g],0,null))
  xs.sort((a,b)=>a-b)
  rows.push([name,g==='gi'?'Genshin':'Star Rail',(xs.reduce((a,b)=>a+b,0)/n).toFixed(1),xs[Math.floor(n*.99)].toFixed(1),...bands.map(([,v])=>pct(xs,x=>x>=v).toFixed(2)+'%')])
 }
 return rows
}

// Random drops graded with the real characters' weights, to separate the scorer from farming habits.
let equivalent=[]
function records(files){
 const unique=new Map()
 for(const f of files)for(const l of fs.readFileSync(f,'utf8').split('\n').filter(Boolean)){
  const r=JSON.parse(l)
  unique.set(JSON.stringify([r.game,r.uid,r.id]),r)
 }
 return [...unique.values()]
}
function simulatedWithReal(files,n){
 const recs=records(files).filter(r=>r.weights)
 const seen=new Set(),rows=[]
 const by={hsr:[],gi:[]}
 for(const r of recs){const k=r.game+r.id;if(seen.has(k))continue;seen.add(k)
  for(let i=0;i<n;i++)by[r.game].push(S.potential(r.game,drop(r.game,'HP'),r.weights,0,null))}
 // Genshin score with the same rarity as each Star Rail grade threshold.
 const h=by.hsr.filter(x=>x!=null).sort((a,b)=>a-b),gs=by.gi.filter(x=>x!=null).sort((a,b)=>a-b)
 if(h.length&&gs.length)equivalent=bands.map(([k,v])=>{const p=h.filter(x=>x<v).length/h.length;return [k,v,gs[Math.min(gs.length-1,Math.floor(p*gs.length))].toFixed(1)]})
 for(const g of ['hsr','gi']){const xs=by[g].filter(x=>x!=null);if(!xs.length)continue
  rows.push([g==='gi'?'Genshin':'Star Rail',seen.size&&[...seen].filter(k=>k.startsWith(g)).length,(xs.reduce((a,b)=>a+b,0)/xs.length).toFixed(1),...bands.map(([,v])=>pct(xs,x=>x>=v).toFixed(2)+'%')])}
 return rows
}
function table(head,rows){return ['| '+head.join(' | ')+' |','|'+head.map(()=>'---').join('|')+'|',...rows.map(r=>'| '+r.join(' | ')+' |')].join('\n')}
function real(files){
 const recs=records(files)
 const out={}
 for(const r of recs){
  if(!r.weights||!Object.values(r.weights).some(Boolean))continue
  const s=S.summary(r.game,{gear:r.gear},r.weights,r.mains)
  const o=out[r.game]??={pieces:[],builds:[]}
  s.scores.forEach((x,i)=>{if(x!=null&&r.gear[i]&&s.ratings[i]!=='?')o.pieces.push(x)})
  // DPS builds only: Genshin leads must deal at least 40% of team damage (Star Rail presets are DPS only).
  if(r.score!=null&&(r.game==='hsr'||r.share>=.4))o.builds.push([s.total,r.score,r.name])
 }
 return out
}
function fit(pts){
 const n=pts.length,mx=pts.reduce((a,p)=>a+p[0],0)/n,my=pts.reduce((a,p)=>a+p[1],0)/n
 const b=pts.reduce((a,p)=>a+(p[0]-mx)*(p[1]-my),0)/pts.reduce((a,p)=>a+(p[0]-mx)**2,0)
 const xs=pts.map(p=>p[0])
 return {n,slope:b,intercept:my-b*mx,min:Math.min(...xs),max:Math.max(...xs)}
}
if(require.main!==module){module.exports={drop};return}
console.log('## Simulated drops ('+(+process.env.N||200000).toLocaleString('en-US')+' per game and profile)\n')
console.log(table(['Weights','Game','Mean','99th pct','≥ S','≥ SS','≥ SSS','≥ WTF'],simulated(+process.env.N||200000)))
const files=process.argv.slice(2)
if(files.length){
 const r=real(files)
 console.log('\n## Real builds\n')
 console.log(table(['Game','Eligible builds','130–139.9%','140–149.9%','150%+'],Object.entries(r).map(([g,o])=>[g,o.builds.length,...[130,140,150].map(v=>o.builds.filter(([,s])=>s>=v&&(v===150||s<v+10)).length)])))
 const rows=[]
 for(const g of ['hsr','gi']){const o=r[g];if(!o)continue
  const xs=o.pieces.sort((a,b)=>a-b),bs=o.builds.map(b=>b[1]).sort((a,b)=>a-b)
  rows.push([g==='gi'?'Genshin':'Star Rail',xs.length,(xs.reduce((a,b)=>a+b,0)/xs.length).toFixed(1),...bands.map(([,v])=>pct(xs,x=>x>=v).toFixed(1)+'%'),bs.length,bs.length?bs[Math.floor(bs.length/2)].toFixed(1)+'%':'—',bs.length?pct(bs,x=>x>=100).toFixed(0)+'%':'—'])}
 console.log(table(['Game','Pieces','Mean piece','≥ S','≥ SS','≥ SSS','≥ WTF','DPS builds','Median benchmark','≥ 100%'],rows))
 console.log('\nBenchmark against average piece score (least squares):\n')
 console.log(table(['Game','Builds','Benchmark at avg piece 40','at 50','at 60'],['hsr','gi'].filter(g=>r[g]?.builds.length>2).map(g=>{const f=fit(r[g].builds.filter(b=>b[0]!=null));return [g==='gi'?'Genshin':'Star Rail',f.n,...[40,50,60].map(x=>Number.isFinite(f.slope)&&x>=f.min&&x<=f.max?(f.intercept+f.slope*x).toFixed(1)+'%':'—')]})))
 console.log('\nRandom drops graded with each sampled character\'s own weights (20,000 per character):\n')
 console.log(table(['Game','Characters','Mean','≥ S','≥ SS','≥ SSS','≥ WTF'],simulatedWithReal(files,20000)))
 console.log('\nGenshin score as rare as each Star Rail threshold:\n')
 console.log(table(['Grade','Star Rail score','Genshin score, same rarity'],equivalent))
 if(process.env.DUMP)for(const g of ['hsr','gi'])for(const b of r[g]?.builds||[])console.log(g,b[2],b[0]?.toFixed(1),b[1].toFixed(1))
}

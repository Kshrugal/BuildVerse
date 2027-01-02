// Artifact and relic grading, following the Fribbels relic scorer.
// Each substat is measured in maximum rolls and multiplied by the character's
// weight for that stat. Flat HP, ATK and DEF count for 40% of their percentage
// stat. The score is a percentage of an ideal piece for the same slot and main
// stat: six rolls in the best available stat and one in each of the next three.
const maxima = {
 hsr:{HP:42.33755,ATK:21.168775,DEF:21.168775,'HP%':4.32,'ATK%':4.32,'DEF%':5.4,SPD:2.6,'CRIT Rate':3.24,'CRIT DMG':6.48,'Effect Hit Rate':4.32,'Effect RES':4.32,'Break Effect':6.48},
 gi:{HP:298.75,ATK:19.45,DEF:23.15,'HP%':5.83,'ATK%':5.83,'DEF%':7.29,'CRIT Rate':3.89,'CRIT DMG':7.77,'Energy Recharge':6.48,'Elemental Mastery':23.31}
}
// Slots whose main stat is chosen: HSR body, feet, sphere, rope; Genshin sands, goblet, circlet.
const chosenMain={hsr:[2,3,4,5],gi:[2,3,4]}
const grades='F F+ D D+ C C+ B B+ A A+ S S+ SS SS+ SSS SSS+ WTF WTF+ AEON'.split(' ')
// Five points per grade. AEON needs verified perfect data in Fribbels, so it stops at WTF+ here.
const grade=n=>n==null||n<=0?'?':grades[Math.min(17,Math.floor(n/5))]
const flatOf={HP:'HP%',ATK:'ATK%',DEF:'DEF%'}
function speedWeights(weights,priority){
 if(priority!==0&&priority!==1)return weights
 return {...weights,SPD:priority}
}
function statWeight(weights,k){
 return flatOf[k]?(weights[flatOf[k]]||0)*.4:weights[k]||0
}
function mainIsUseful(game,slot,main,weights,mains){
 if(slot==null||!chosenMain[game].includes(+slot))return true
 return !!mains?.[slot]?.includes(main)||statWeight(weights,main)>0
}
function idealScore(game,main,weights){
 const best=Object.keys(maxima[game]).filter(k=>k!==main).map(k=>statWeight(weights,k)).sort((a,b)=>b-a)
 const ideal=6*best[0]+best[1]+best[2]+best[3]
 return ideal>0?ideal:null
}
function pieceDetail(game,piece,weights,slot,mains){
 const max=maxima[game]
 let main=piece[3][0]
 // A wrong main stat is compared with the ideal piece for the slot's best main stat.
 if(!mainIsUseful(game,slot,main,weights,mains)&&mains?.[slot]?.length)main=mains[slot][0]
 const ideal=idealScore(game,main,weights)
 if(!ideal)return null
 const lines=piece[4].map(([stat,,,v,units])=>{
  const rolls=units??(v/max[stat]||0),weight=statWeight(weights,stat)
  return {stat,rolls,weight,points:100*rolls*weight/ideal}
 })
 return {main,ideal,lines,score:Math.min(100,lines.reduce((sum,l)=>sum+l.points,0))}
}
function potential(game,piece,weights,slot,mains){
 if(!piece)return 0
 return pieceDetail(game,piece,weights,slot,mains)?.score??null
}
function rating(game,piece,score,weights,slot,mains){
 if(!piece||score==null)return '?'
 if(piece[5]!=null&&piece[5]!==5)return '?'
 if(!mainIsUseful(game,slot,piece[3][0],weights,mains))return '?'
 return grade(score)
}
function summary(game,c,weights,mains){
 const scores=Array.from({length:game==='hsr'?6:5},(_,i)=>potential(game,c.gear[i],weights,i,mains))
 const ratings=scores.map((n,i)=>c.gear[i]?rating(game,c.gear[i],n,weights,i,mains):'—')
 const total=scores.includes(null)?null:scores.reduce((a,b)=>a+b,0)/scores.length
 return {scores,ratings,total}
}
const fmt=n=>n==null?'—':(Math.floor(n*10+0.0001)/10).toFixed(1)
if(typeof module!=='undefined')module.exports={speedWeights,maxima,grade,potential,rating,summary,fmt,statWeight}

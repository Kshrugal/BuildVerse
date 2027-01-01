const maxima = {
 hsr:{HP:42.33755,ATK:21.168775,DEF:21.168775,'HP%':4.32,'ATK%':4.32,'DEF%':5.4,SPD:2.6,'CRIT Rate':3.24,'CRIT DMG':6.48,'Effect Hit Rate':4.32,'Effect RES':4.32,'Break Effect':6.48},
 gi:{HP:298.75,ATK:19.45,DEF:23.15,'HP%':5.83,'ATK%':5.83,'DEF%':7.29,'CRIT Rate':3.89,'CRIT DMG':7.77,'Energy Recharge':6.48,'Elemental Mastery':23.31}
}
const grades='F F+ D D+ C C+ B B+ A A+ S S+ SS SS+ SSS SSS+ WTF WTF+ AEON'.split(' ')
const grade=n=>grades[Math.min(18,Math.floor(n/5))]
function potential(game,piece,weights){
 if(!piece)return 0
 const max=maxima[game]
 const weight=k=>['HP','ATK','DEF'].includes(k)?(weights[k+'%']||0)*.4:weights[k]||0
 const best=Object.keys(max).filter(k=>k!==piece[3][0]).map(weight).sort((a,b)=>b-a)
 const ideal=5*best[0]+best.slice(0,4).reduce((a,b)=>a+b,0)
 if(!ideal)return null
 const value=piece[4].reduce((sum,[k,,count,v,units])=>sum+(units??(v/max[k]||0))*weight(k),0)
 return Math.min(100,100*value/ideal)
}
function summary(game,c,weights){
 const scores=Array.from({length:game==='hsr'?6:5},(_,i)=>potential(game,c.gear[i],weights))
 return {scores,total:scores.includes(null)?null:scores.reduce((a,b)=>a+b,0)/scores.length}
}
const fmt=n=>n==null?'—':(Math.floor(n*10+0.0001)/10).toFixed(1)

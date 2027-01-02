// Sensitivity check for a four-piece bonus. Give every slot the same number of
// correctly main-statted drops. The extra pool may supply only one of five slots.
// This measures flexibility at fixed inventory size, not resin or farming time.
const {drop}=require('./audit_parity.js')
const {potential}=require('./public/score.js')
const weights={'ATK%':.75,'CRIT Rate':1,'CRIT DMG':1}
const mains=['HP','ATK','ATK%','Pyro DMG','CRIT DMG']
const trials=5000
function best(main,slot){
 let max=0
 for(let i=0;i<10;i++)max=Math.max(max,potential('gi',drop('gi',main),weights,slot))
 return max
}
let strict=0,flexible=0
for(let i=0;i<trials;i++){
 const on=mains.map(best),off=mains.map(best)
 const total=on.reduce((a,b)=>a+b,0)
 strict+=total
 flexible+=total+Math.max(0,...off.map((x,j)=>x-on[j]))
}
console.log('Mean piece grades', {onSet:strict/(5*trials),oneOffPiece:flexible/(5*trials)})

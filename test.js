// Run with node test.js. Saber reference values use full precision rolls.
const assert=require('node:assert/strict')
const source=require('node:fs').readFileSync('public/score.js','utf8')
const {summary,fmt,potential}=new Function(source+';return {summary,fmt,potential}')()
const weights={'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75}
const piece=(main,stats)=>[null,15,'',[main],Object.entries(stats).map(([k,v])=>[k,'',1,v])]
const gear=[
 piece('HP',{'ATK%':4.32,'CRIT Rate':8.424,'CRIT DMG':18.144,'Break Effect':5.832}),
 piece('ATK',{HP:38.1038,SPD:7.2,'CRIT Rate':12.312,'CRIT DMG':5.832}),
 piece('CRIT DMG',{'ATK%':3.456,'DEF%':19.44,SPD:2,'CRIT Rate':8.1}),
 piece('SPD',{ATK:16.93502,'ATK%':8.208,'CRIT Rate':2.592,'CRIT DMG':23.328}),
 piece('Wind DMG',{ATK:19.051896,DEF:21.168773,'CRIT Rate':5.508,'CRIT DMG':29.808}),
 piece('ATK%',{ATK:40.220669,'HP%':4.32,'CRIT Rate':8.748,'CRIT DMG':12.312})
]
const result=summary('hsr',{gear},weights)
assert.deepEqual(result.scores.map(fmt),['76.3','60.6','43.9','75.3','81.6','70.8'])
assert.equal(fmt(result.total),'68.1')
assert.equal(summary('gi',{gear:[]},weights).total,0)
const flower=piece('HP',{})
flower[4]=[['CRIT Rate','',6,23.3,6],['CRIT DMG','',1,7.8,1],['ATK%','',1,5.8,1],['ATK','',1,19,1]]
assert.equal(fmt(potential('gi',flower,weights)),'100.0')
assert.equal(potential('gi',piece('CRIT Rate',{}),{'CRIT Rate':1}),null)
console.log('Saber and artifact scoring checks passed')
const {peerRank,matchedScore}=require('./public/rarity')
const sample=Array.from({length:100},(_,i)=>i)
assert.equal(peerRank(50,sample),.505)
assert.equal(peerRank(98,sample),null)
assert.equal(peerRank(50,sample.slice(1)),null)
assert.equal(matchedScore(.5,sample),49.5)
assert.equal(matchedScore(.5,sample.map(()=>55)),null)
assert.equal(matchedScore(null,sample),null)

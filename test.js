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
// Raiden pieces from the reported showcase. CRIT DMG counts as much as CRIT Rate.
const raiden={'ATK%':.5,'Elemental Mastery':.5,'Energy Recharge':.5,'CRIT Rate':1,'CRIT DMG':1}
const art=(main,subs,rarity=5)=>[null,20,'',[main],subs.map(([k,v])=>[k,'',1,v]),rarity]
const raidenFlower=art('HP',[['CRIT DMG',37.3],['CRIT Rate',3.9],['DEF',19],['Elemental Mastery',42]])
const raidenGoblet=art('ATK%',[['DEF',37],['DEF%',11.7],['CRIT DMG',24.9],['ATK',14]])
assert.equal(fmt(potential('gi',raidenFlower,raiden,0)),'83.7')
assert.equal(fmt(potential('gi',raidenGoblet,raiden,3)),'41.8')
const {rating}=new Function(source+';return {rating}')()
assert.equal(rating('gi',raidenGoblet,41.7,raiden,3,{3:['Electro DMG']}),'A')
// A main stat with no weight gets no grade, as in Fribbels.
assert.equal(rating('gi',art('DEF%',[]),50,raiden,3,{3:['Electro DMG']}),'?')
assert.equal(rating('gi',raidenFlower,83.7,raiden,0),'WTF')
assert.equal(rating('gi',art('HP',[['CRIT Rate',10]],4),30,raiden,0),'?')
console.log('Saber and artifact scoring checks passed')
const {peerRank,matchedScore}=require('./public/rarity')
const sample=Array.from({length:100},(_,i)=>i)
assert.equal(peerRank(50,sample),.505)
assert.equal(peerRank(98,sample),null)
assert.equal(peerRank(50,sample.slice(1)),null)
assert.equal(matchedScore(.5,sample),49.5)
assert.equal(matchedScore(.5,sample.map(()=>55)),null)
assert.equal(matchedScore(null,sample),null)
const {validateSample,mergePool,peersFor,sampleRange,studyVersion,cohortKey}=require('./public/rarity')
const group=cohortKey({id:'1',lv:80,member:{unit:'test',rank:0,refine:1,level:80,weapon:'w',talents:[1,2,3]},weapon:['','', 'S1',80]})
const a={version:studyVersion,id:'a'.repeat(36),game:'hsr',group,rotation:'default',score:90}
const b={...a,id:'b'.repeat(36)}
assert.deepEqual(validateSample({...a,nickname:'hidden',uid:'hidden'}),a)
assert.throws(()=>validateSample({...a,score:201}))
assert.throws(()=>validateSample({...a,version:'old'}))
assert.equal(mergePool([a,b,b]).length,2)
assert.deepEqual(peersFor(a,[a,b,b,{...b,score:85},{...b,score:70,rotation:'alt'}]),[85])
assert.deepEqual(peersFor(a,[{...b,group:'other'},{...b,game:'gi'}]),[])
assert.ok(sampleRange(.5,100)[0]<.41&&sampleRange(.5,100)[1]>.59)
console.log('Score file validation and peer checks passed')
const boardsSource=require('node:fs').readFileSync('public/boards.js','utf8')
const ranks=new Function('num','esc','fmt',boardsSource+';return {boardResults,sourceRank}')(String,x=>String(x).replaceAll('<','&lt;'),fmt)
assert.equal(ranks.sourceRank(10,200),'#10 / 200 · Top 5.00%')
const hiddenRank=ranks.boardResults({generated:'today',depth:100,boards:[{team:['A'],mode:'dps',total:2000,published:2,first:160,cutoff:150,milestones:[]}]},true)
assert.match(hiddenRank,/Exact rank unavailable/)
assert.ok(!hiddenRank.includes('Top '))
const aka=ranks.boardResults({at:0,boards:[{name:'<test>',weapon:'bow',code:'1',rank:20,total:2000,approx:true,variantId:'100er',result:50}]},false)
assert.match(aka,/Approx. #20/)
assert.ok(!aka.includes('<test>'))
console.log('Leaderboard display checks passed')
const combatJS=require('node:fs').readFileSync('public/combat.js','utf8')
const uiState={teams:{},edits:{},leads:{}}
const ui=new Function('state',combatJS+';return {requestFor,simKey,result,teamResult,ranking,sims,separateTeam}')(uiState)
const lead={unit:'amber',rank:0,weapon:'skywardharp',refine:1,level:90}
const giBuild={key:'gi:amber',p:{game:'gi',fetched:1},c:{member:lead}}
const initial=ui.simKey(giBuild)
ui.sims.set(initial,{score:109,choice:'presetA'})
uiState.teams[giBuild.key]='presetB'
assert.equal(ui.simKey(giBuild),initial)
assert.ok(ui.separateTeam(giBuild))
assert.notEqual(ui.simKey(giBuild,true),initial)
ui.sims.set(ui.simKey(giBuild,true),{score:52})
assert.equal(ui.result(giBuild).score,109)
assert.equal(ui.teamResult(giBuild).score,52)
uiState.edits[giBuild.key]={members:[{...lead},{unit:'other'}],actions:'1 skill'}
assert.equal(ui.simKey(giBuild),initial)
uiState.edits[giBuild.key].members[0].refine=2
assert.notEqual(ui.simKey(giBuild),initial)
assert.deepEqual(ui.requestFor(giBuild).edit,{lead:{...lead,refine:2}})
const hsrBuild={key:'hsr:first',p:{game:'hsr',fetched:1}}
uiState.teams[hsrBuild.key]='team2'
assert.equal(ui.requestFor(hsrBuild).choice,'team2')
assert.equal(ui.simKey(hsrBuild),ui.simKey(hsrBuild,true))
console.log('Default benchmark and team preview checks passed')

const {matchedBand}=require('./public/rarity')
assert.equal(matchedBand(.95,100,sample),null)
const band=matchedBand(.5,100,sample)
assert.ok(band[0]<49.5&&band[1]>49.5)
const editor=require('node:fs').readFileSync('public/editor.js','utf8')
const match=new Function(editor.slice(editor.indexOf('function compatibleRotation'),editor.indexOf('async function teamEditor'))+';return compatibleRotation')()
const presets=[{id:'demo',team:['a','b','c','d'],requirements:{b:2}}]
const party=['a','c','d','b'].map(unit=>({unit,rank:1}))
assert.equal(match(presets,party),undefined)
party[3].rank=2
assert.equal(match(presets,party).id,'demo')
party[3].unit='x'
assert.equal(match(presets,party),undefined)

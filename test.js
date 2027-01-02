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
const combatJS=require('node:fs').readFileSync('public/combat.js','utf8')
const uiState={teams:{},edits:{},leads:{}}
const ui=new Function('state',combatJS+';return {requestFor,simKey,result,ranking,sims}')(uiState)
const lead={unit:'amber',rank:0,weapon:'skywardharp',refine:1,level:90}
const giBuild={key:'gi:amber',p:{game:'gi',fetched:1},c:{member:lead}}
const initial=ui.simKey(giBuild)
ui.sims.set(initial,{score:109,choice:'presetA'})
// Picking another rotation or team replaces the benchmark instead of adding a second score.
uiState.teams[giBuild.key]='presetB'
assert.notEqual(ui.simKey(giBuild),initial)
assert.equal(ui.requestFor(giBuild).choice,'presetB')
assert.equal(ui.result(giBuild),undefined)
const teamEdit={members:[{...lead},{unit:"other"}],actions:"1 skill"}
uiState.edits[giBuild.key]=teamEdit
assert.deepEqual(ui.requestFor(giBuild).edit,teamEdit)
delete uiState.edits[giBuild.key]
uiState.leads[giBuild.key]={...lead,refine:2}
assert.deepEqual(ui.requestFor(giBuild).edit,{lead:{...lead,refine:2}})
const hsrBuild={key:'hsr:first',p:{game:'hsr',fetched:1}}
uiState.teams[hsrBuild.key]='team2'
assert.equal(ui.requestFor(hsrBuild).choice,'team2')
console.log('Selected team benchmark checks passed')

const editor=require('node:fs').readFileSync('public/editor.js','utf8')
const match=new Function(editor.slice(editor.indexOf('function compatibleRotation'),editor.indexOf('async function teamEditor'))+';return compatibleRotation')()
const presets=[{id:'demo',team:['a','b','c','d'],requirements:{b:2}}]
const party=['a','c','d','b'].map(unit=>({unit,rank:1}))
assert.equal(match(presets,party),undefined)
party[3].rank=2
assert.equal(match(presets,party).id,'demo')
party[3].unit='x'
assert.equal(match(presets,party),undefined)

// Cross-game parity: random drops graded with the same weights should reach S and SS about equally often.
{
 const {drop}=require('./audit_parity.js'),S=require('./public/score.js')
 const w={'CRIT Rate':1,'CRIT DMG':1,'ATK%':.75},rate=(g,v)=>{let n=0;for(let i=0;i<40000;i++)if(S.potential(g,drop(g,'HP'),w,0,null)>=v)n++;return n/40000}
 for(const v of [50,60]){
  const h=rate('hsr',v),g=rate('gi',v)
  if(Math.abs(g-h)/h>.2)throw Error('Grade parity drifted at '+v+': Star Rail '+h+', Genshin '+g)
 }
 console.log('Cross-game grade parity checks passed')
}

{
 const S=require('./public/score.js')
 const original={...weights,SPD:1}
 const scores=priority=>S.summary('hsr',{gear},S.speedWeights(original,priority)).scores.map(fmt)
 assert.deepEqual(scores(0),result.scores.map(fmt))
 assert.deepEqual(scores(1),scores(undefined))
 assert.equal(original.SPD,1)
 assert.equal(scores(1)[1],'85.3')
 assert.equal(scores(0)[1],'60.6')
 const app=require('node:fs').readFileSync('public/app.js','utf8')
 const state={pinned:['p:1','p:2','other:2']},profiles={p:{chars:[{id:'2'}]}}
 new Function('state','profiles',app.slice(app.indexOf('function prunePins'),app.indexOf('let comparing=false')))(state,profiles)
 assert.deepEqual(state.pinned,['p:2'])
 console.log('SPD and replaced roster checks passed')
}
async function coldStart(){
 const p={game:'gi',uid:'123456789',session:'old'},b={pid:'p',p}
 let uploads=0
 const mock=async(path,data)=>{
  if(path.startsWith('/import/')){uploads++;return {session:'new'}}
  if(data.session==='old')throw Object.assign(Error('expired'),{expired:true})
  return data.session
 }
 const src=editor.slice(editor.indexOf('const importsByProfile'),editor.indexOf('async function importRoster'))
 const api=new Function('profiles','post','save',src+';return {simulatePost,importsByProfile}')({p},mock,()=>{})
 api.importsByProfile.set('p',{data:{}})
 const requests=[1,2].map(()=>api.simulatePost(b,'/simulate/gi/123456789',{session:'old'}))
 assert.deepEqual(await Promise.all(requests),['new','new'])
 assert.equal(uploads,1)
}
coldStart().catch(e=>{console.error(e);process.exitCode=1})

// Equivalent maximum-roll layouts have the same grade across games.
const scoreLib=require('./public/score.js')
for (const primary of ['HP%','ATK%','DEF%']) {
 const w={'CRIT Rate':1,'CRIT DMG':1,[primary]:.75}
 for (let count=1;count<=6;count++) {
  const scores=['gi','hsr'].map(game=>{
   const m=scoreLib.maxima[game]
   const p=piece('ATK',{'CRIT Rate':count*m['CRIT Rate'],'CRIT DMG':m['CRIT DMG'],[primary]:.9*m[primary],HP:m.HP})
   return potential(game,p,w,1)
  })
  assert.ok(Math.abs(scores[0]-scores[1])<1e-8)
  assert.equal(scoreLib.grade(scores[0]),scoreLib.grade(scores[1]))
 }
}

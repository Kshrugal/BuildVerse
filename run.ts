import {RelicAugmenter} from 'lib/relics/relicAugmenter'
import {readFileSync} from 'node:fs'
import {Metadata} from 'lib/state/metadataInitializer'
import {CharacterConverter} from 'lib/importer/characterConverter'
import {StatKey} from 'lib/optimization/engine/config/keys'
import {SELF_ENTITY_INDEX} from 'lib/optimization/engine/config/tag'
import {type ElementName} from 'lib/constants/constants'
import {DEFAULT_TEAM} from 'lib/constants/constants'
import {ScoringConfigType} from 'types/metadata'
import {prepareOrchestrator,executeOrchestrator,resolveSimulationMetadata} from 'lib/simulations/orchestrator/runDpsScoreBenchmarkOrchestrator'
import {getSimScoreGrade} from 'lib/scoring/dpsScore'
import {getGameMetadata} from 'lib/state/gameMetadata'
import {RelicScorer} from 'lib/relics/scoring/relicScorer'
Metadata.initialize()
if(process.argv[2]==="mains"){console.log(JSON.stringify(Object.fromEntries(Object.entries(getGameMetadata().characters).map(([id,c])=>[id,Object.fromEntries(['Body','Feet','PlanarSphere','LinkRope'].map((part,i)=>[i+2,(c.scoringMetadata?.parts?.[part]||[]).map(s=>s.replace(/ Boost$/,''))]))]))));process.exit(0)}
if(process.argv[2]==="weights"){console.log(JSON.stringify(Object.fromEntries(Object.entries(getGameMetadata().characters).map(([id,c])=>[id,c.scoringMetadata?.stats]))));process.exit(0)}
globalThis.SEQUENTIAL_BENCHMARKS=true
const raw=JSON.parse(readFileSync(0,'utf8'))
const character=CharacterConverter.convert(raw)
const configType=raw.role||ScoringConfigType.DPS
const roles=Object.values(ScoringConfigType).filter(role=>resolveSimulationMetadata(character,role,DEFAULT_TEAM))
const simulation=resolveSimulationMetadata(character,configType,DEFAULT_TEAM)
if(!simulation){
 console.log(JSON.stringify({error:'No Fribbels preset for this role.',roles}))
 process.exit(0)
}
const options=[{id:'default',name:'Default'}]
for(const [i,t] of (simulation.leaderboardTeams||[]).entries()){
 if(t.teammates?.length===3)options.push({id:'team'+i,name:t.teammates.map(x=>getGameMetadata().characters[x.characterId]?.name).join(' / ')})
}
const choice=/^team[0-9]+$/.test(process.argv[2])?process.argv[2]:'default'
if(choice.startsWith('team')){
 simulation.teammates=simulation.leaderboardTeams[+choice.slice(4)].teammates.map(t=>({characterId:t.characterId,lightCone:t.lightCones[0],characterEidolon:0,characterEx:0,lightConeSuperimposition:1}))
}
if(raw.team)simulation.teammates=raw.team.map(t=>({characterId:t.unit,lightCone:t.weapon,characterEidolon:t.rank,lightConeSuperimposition:t.refine,characterEx:0}))
if(raw.saved)for(const item of raw.saved){
 const relic=RelicAugmenter.augment(item)
 if(relic)character.equipped[relic.part]=relic
}
if(process.argv[2]==='relics'){
 // Fribbels' own relic grades for the equipped set, used to check score.js.
 console.log(JSON.stringify(Object.values(character.equipped).map(r=>{const s=RelicScorer.scoreCurrentRelic(r,character.id);return {part:r.part,percent:s.percentScore,rating:s.rating}})))
 process.exit(0)
}
if(Object.keys(character.equipped).length!==6)throw Error('Incomplete relics')
const o=prepareOrchestrator(character,{configType,simulation},character.equipped,{})
await executeOrchestrator(o,{scoreOnly:true})
const r=o.originalSimResult,p=r.primaryActionStats
const value=k=>r.x.getActionValueByIndex(StatKey[k],SELF_ENTITY_INDEX)
const stats={ATK:value('ATK'),SPD:value('SPD'),'CRIT Rate':p.sourceEntityCR,'CRIT DMG':p.sourceEntityCD,'DMG %':p.sourceEntityElementDmgBoost+p.BOOST}
// Combat stats exactly as Fribbels' scoring card shows them (CharacterCardCombatStats):
// team buffs, set conditionals, light cone passives, traces and the primary action's on-hit buffs.
const element=getGameMetadata().characters[character.id].element as ElementName
const elementBoost:Record<string,string>={Physical:'PHYSICAL_DMG_BOOST',Fire:'FIRE_DMG_BOOST',Ice:'ICE_DMG_BOOST',Lightning:'LIGHTNING_DMG_BOOST',Wind:'WIND_DMG_BOOST',Quantum:'QUANTUM_DMG_BOOST',Imaginary:'IMAGINARY_DMG_BOOST'}
const hasPrimary=!!p&&(p.sourceEntityCR>0||p.sourceEntityCD>0)
const combat=[
 value('HP'),value('ATK'),value('DEF'),value('SPD'),
 hasPrimary?p.sourceEntityCR:value('CR'),
 hasPrimary?p.sourceEntityCD:value('CD'),
 value('EHR'),value('RES'),value('BE'),
 hasPrimary?p.sourceEntityElementDmgBoost+p.BOOST:value('BOOST')+value(elementBoost[element]),
]
const team=simulation.teammates.map(t=>({...t,name:getGameMetadata().characters[t.characterId].name,cone:getGameMetadata().lightCones[t.lightCone].name}))
const members=[{unit:character.id,weapon:character.form.lightCone,rank:character.form.characterEidolon,refine:character.form.lightConeSuperimposition},...team.map(t=>({unit:t.characterId,rank:t.characterEidolon,weapon:t.lightCone,refine:t.lightConeSuperimposition}))]
console.log(JSON.stringify({roles,role:configType,members,score:o.percent*100,grade:getSimScoreGrade(o.percent,true,6),damage:r.simScore,baseline:o.benchmarkBaselineScore,benchmark:o.benchmarkSimScore,max:o.perfectionSimScore,team,stats,combat,rotation:r.rotationDamage,ratio:r.simScore/o.benchmarkSimScore*100,options,choice}))

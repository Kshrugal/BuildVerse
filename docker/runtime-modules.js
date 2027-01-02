// Copy only the packages the Fribbels bundle imports at run time (and their
// dependencies) from the full install, so the image skips ~240 MB of UI packages.
const fs=require('fs'),path=require('path')
const [from,to,...roots]=process.argv.slice(2)
const seen=new Set()
function add(name){
  if(seen.has(name))return
  const dir=path.join(from,name)
  if(!fs.existsSync(dir))return
  seen.add(name)
  const pkg=JSON.parse(fs.readFileSync(path.join(dir,'package.json'),'utf8'))
  for(const dep of Object.keys({...pkg.dependencies,...pkg.optionalDependencies}))add(dep)
  for(const [dep,meta] of Object.entries(pkg.peerDependencies||{}))if(!pkg.peerDependenciesMeta?.[dep]?.optional)add(dep)
}
roots.forEach(add)
for(const name of seen)fs.cpSync(path.join(from,name),path.join(to,name),{recursive:true,dereference:true})
console.log('runtime packages:',[...seen].sort().join(' '))

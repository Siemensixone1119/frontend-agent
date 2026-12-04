// Probe just this workspace with the installed Desktop SDK; never enumerate global skills.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath,pathToFileURL } from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url));
const sdk=await import(pathToFileURL(process.argv[2]||'/usr/lib/Cline/bin/desktop-backend/plugin-runtime/node_modules/@cline/sdk/dist/index.js'));
for(const [factory,relative] of [[sdk.createSkillsConfigDefinition,'.cline/skills'],[sdk.createWorkflowsConfigDefinition,'.clinerules/workflows']]){
  const dir=path.join(root,relative); const def=factory({workspacePath:root});
  if(!def.directories.includes(dir))throw Error(`SDK не ищет ${dir}`);
  const names=[]; for(const f of await def.discoverFiles(dir)){
    if(!def.includeFile(f.fileName,f.filePath))continue;
    if(!path.resolve(f.filePath).startsWith(dir+path.sep))throw Error('Неожиданный внешний путь');
    const parsed=def.parseFile({...f,content:await fs.readFile(f.filePath,'utf8')});
    names.push(def.resolveId(parsed));
  }
  const expected=(await fs.readdir(dir,{withFileTypes:true})).filter(d=>def.type==='skill'?d.isDirectory():d.name.endsWith('.md')).map(d=>def.type==='skill'?d.name:d.name.slice(0,-3)).sort();
  if(!names.length||JSON.stringify(names.sort())!==JSON.stringify(expected))throw Error(`Несовпадение: ${names} vs ${expected}`);
  console.log(def.type,names.length, names.join(', '));
}

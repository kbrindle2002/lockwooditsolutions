import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {verifyProduction} from './verify-production-recovery.mjs';

export async function verifyFault(manifest, config, identity, transport=fetch) {
  // This descriptor comes from the offline-verified fault preparation, never a provider.
  if(identity.kind!=='homepage-only-functional-outage' || identity.changedFile!=='app/index.html' ||
     identity.marker!=='LITS-CONTROLLED-HOMEPAGE-OUTAGE-BBF72C1' || identity.httpStatus!==200 ||
     identity.faultSha256!=='802edd40fc76b0710691aaeda485ea93da4e1b5ed687d7e041545d15a374fe9b' ||
     identity.originalArchiveSha256!=='5f1b4ce9a3275a72acfb23d13c96247b79d590f940042c930690d4013cf403b5' ||
     identity.originalManifestSha256!=='5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde') throw Error('Invalid fault descriptor');
  const copy=structuredClone(manifest);
  const home=copy.files.find(f=>f.path==='app/index.html');
  if(!home) throw Error('Missing homepage');
  home.sha256=identity.faultSha256;
  return verifyProduction('https://lockwooditsolutions.com/',copy,config,transport);
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  console.log(await verifyFault(JSON.parse(await readFile('release/manifest.json','utf8')),
    JSON.parse(await readFile('release/app/staticwebapp.config.json','utf8')),
    JSON.parse(await readFile('fault/fault-identity.json','utf8'))));
}

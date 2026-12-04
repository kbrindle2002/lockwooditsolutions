import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
export async function verifyProduction(url,manifest,config,transport=fetch) {
  if(url!=='https://lockwooditsolutions.com/') throw Error('Only fixed production origin permitted');
  const origin='https://lockwooditsolutions.com';
  const redirectSources=new Set(config.routes.filter(r=>r.redirect).map(r=>r.route.replace(/\/$/,'')));
  const files=manifest.files.filter(f=>f.path.startsWith('app/'));
  let checked=0,redirects=0;
  for(const f of files) {
    const name=f.path.slice(4);let path;
    if(name.endsWith('.html')) {
      if(['404.html','404/index.html','_not-found/index.html'].includes(name)) continue;
      path='/'+name.replace(/index\.html$/,'');
      if(redirectSources.has(path.replace(/\/$/,''))) continue;
    } else if(/\.(js|css|png|svg|xml|ico)$/.test(name)) path='/'+name;
    else continue;
    const r=await transport(origin+path,{redirect:'manual',signal:AbortSignal.timeout(20000)});
    if(r.status!==200 || hash(Buffer.from(await r.arrayBuffer()))!==f.sha256) throw Error(`Production payload mismatch: ${path}`);
    if(path==='/') for(const [key,value] of Object.entries(config.globalHeaders))
      if(r.headers.get(key)!==value) throw Error(`Production header mismatch: ${key}`);
    checked++;
  }
  for(const rule of config.routes.filter(r=>r.redirect)) {
    const r=await transport(origin+rule.route.replace('*','recovery-check'),{redirect:'manual',signal:AbortSignal.timeout(20000)});
    if(r.status!==rule.statusCode || r.headers.get('location')!==rule.redirect) throw Error('Production redirect mismatch');
    redirects++;
  }
  const missing=await transport(origin+'/nonexistent-recovery-check',{redirect:'manual',signal:AbortSignal.timeout(20000)});
  const notFound=files.find(f=>f.path==='app/404.html');
  if(missing.status!==404 || hash(Buffer.from(await missing.arrayBuffer()))!==notFound?.sha256) throw Error('Production 404 mismatch');
  const api=await transport(origin+'/api/contacts-create',{method:'OPTIONS',redirect:'manual',signal:AbortSignal.timeout(20000)});
  if(api.status!==204) throw Error('Production API preflight failed');
  // Read-only current-production byte checks; never submit a contact request.
  for(const [path,file] of [['/','app/index.html'],['/contact/','app/contact/index.html']]) {
    const r=await transport('https://lockwooditsolutions.com'+path,{redirect:'manual',signal:AbortSignal.timeout(20000)});
    if(r.status!==200 || hash(Buffer.from(await r.arrayBuffer()))!==files.find(f=>f.path===file)?.sha256)
      throw Error('Production differs from retained release; stop rehearsal');
  }
  return {productionFiles:checked,redirects,notFound:404,apiOptions:204,productionBytes:'matched',emailSent:false};
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  console.log(await verifyProduction('https://lockwooditsolutions.com/',
    JSON.parse(await readFile('release/manifest.json','utf8')),
    JSON.parse(await readFile('release/app/staticwebapp.config.json','utf8'))));
}

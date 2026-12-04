import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {verifyProduction} from './verify-production-recovery.mjs';
function fixture(mode='ok') {
  const content={'/':'healthy','/contact/':'contact','/404.html':'missing','/asset.js':'asset'};
  const manifest={files:Object.entries(content).map(([path,body])=>({path:'app'+(path==='/'?'/index.html':path==='/contact/'?'/contact/index.html':path),sha256:createHash('sha256').update(body).digest('hex')}))};
  const config={routes:[],globalHeaders:{'X-Content-Type-Options':'nosniff'}};let calls=0;
  async function transport(address,options) {
    assert.ok(!options.method || options.method==='OPTIONS');assert.equal(options.redirect,'manual');calls++;
    const u=new URL(address);assert.equal(u.origin,'https://lockwooditsolutions.com');
    let status=200,body=content[u.pathname]||'';
    if(u.pathname==='/nonexistent-recovery-check'){status=404;body='missing';}
    if(u.pathname==='/api/contacts-create'){status=204;body='';}
    if(mode==='fault-remains' && u.pathname==='/')body='maintenance';
    if(mode==='api-fails' && options.method==='OPTIONS')status=500;
    return {status,headers:new Headers(config.globalHeaders),arrayBuffer:async()=>Buffer.from(body)};
  }
  return {manifest,config,transport,count:()=>calls};
}
test('restored production verified using mocked GET/OPTIONS only',async()=>{const f=fixture();const r=await verifyProduction('https://lockwooditsolutions.com/',f.manifest,f.config,f.transport);assert.equal(r.emailSent,false);assert.equal(r.productionFiles,3);});
for(const mode of ['fault-remains','api-fails'])test(`rejects incomplete recovery: ${mode}`,async()=>{const f=fixture(mode);await assert.rejects(verifyProduction('https://lockwooditsolutions.com/',f.manifest,f.config,f.transport));});
test('wrong target rejected before any network operation',async()=>{const f=fixture();await assert.rejects(verifyProduction('https://example.com/',f.manifest,f.config,f.transport));assert.equal(f.count(),0);});

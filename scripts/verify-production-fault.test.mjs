import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {verifyFault} from './verify-production-fault.mjs';
globalThis.fetch=()=>{throw Error('Live network prohibited');};
const identity={"kind": "homepage-only-functional-outage", "changedFile": "app/index.html", "marker": "LITS-CONTROLLED-HOMEPAGE-OUTAGE-BBF72C1", "httpStatus": 200, "faultSha256": "802edd40fc76b0710691aaeda485ea93da4e1b5ed687d7e041545d15a374fe9b", "originalArchiveSha256": "5f1b4ce9a3275a72acfb23d13c96247b79d590f940042c930690d4013cf403b5", "originalManifestSha256": "5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde"};
const maintenance="<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><title>Scheduled recovery rehearsal</title><h1>Scheduled recovery rehearsal</h1><p>LITS-CONTROLLED-HOMEPAGE-OUTAGE-BBF72C1</p><p>The homepage is temporarily unavailable. Contact and support remain available.</p><a href=\"/contact/\">Contact</a><a href=\"/support/\">Client support</a></html>";
const hash=b=>createHash('sha256').update(b).digest('hex');
function fixture(mode='ok',elapsed=()=>0) {
 const files={'/':'healthy','/contact/':'contact','/404.html':'missing'};
 const manifest={files:Object.entries(files).map(([p,b])=>({path:p==='/'?'app/index.html':p==='/contact/'?'app/contact/index.html':'app/404.html',sha256:hash(b)}))};
 const config={routes:[],globalHeaders:{}};let calls=0;const observations=[];
 const transport=async(url,opts)=>{
   calls++;assert.ok(!opts.method || opts.method==='OPTIONS');
   assert.equal(new URL(url).origin,'https://lockwooditsolutions.com');
   const parsed=new URL(url);const p=parsed.pathname;let body=p==='/'?maintenance:files[p]||'missing';
   if(p==='/')observations.push(parsed.searchParams.get('lits_recovery_observation'));
   let status=p==='/nonexistent-recovery-check'?404:p==='/api/contacts-create'?204:200;
   if(mode==='unchanged-home' && p==='/')body='healthy';
   if(mode==='contact-changed' && p==='/contact/')body='changed';
   if(mode==='cached-home' && p==='/') {
     assert.equal(opts.cache,'no-store');
     assert.equal(opts.headers['Cache-Control'],'no-cache, no-store');
     assert.equal(opts.headers.Pragma,'no-cache');
     if(!parsed.searchParams.has('lits_recovery_observation') && opts.cache!=='no-store')body='healthy';
   }
   if(mode==='unavailable-home' && p==='/')status=503;
   if(mode==='stale-canonical' && p==='/' && !parsed.searchParams.has('lits_recovery_observation'))body='healthy';
   // Simulate an edge that retains baseline bytes despite client no-cache headers.
   if(mode==='edge-cache' && p==='/' && elapsed()<30)body='healthy';
   return {status,headers:new Headers(),arrayBuffer:async()=>Buffer.from(body)};
 };
 return {manifest,config,transport,calls:()=>calls,observations};
}
test('fault observation checks homepage and unchanged contact using GET/OPTIONS only',async()=>{const f=fixture();await verifyFault(f.manifest,f.config,identity,f.transport);assert.equal(f.manifest.files[0].sha256,hash('healthy'));});
for(const mode of ['unchanged-home','contact-changed'])test('reject '+mode,async()=>{const f=fixture(mode);await assert.rejects(verifyFault(f.manifest,f.config,identity,f.transport));});
test('wrong fault digest rejected before requests',async()=>{const f=fixture();await assert.rejects(verifyFault(f.manifest,f.config,{...identity,faultSha256:'a'.repeat(64)},f.transport));assert.equal(f.calls(),0);});

test('cached baseline simulation requires fresh query and no-cache headers, with no polling',async()=>{
 const f=fixture('cached-home');await verifyFault(f.manifest,f.config,identity,f.transport);
 assert.equal(f.calls(),8);assert.equal(f.observations.length,4);
 assert.equal(f.observations[0],null);assert.ok(f.observations[1]);assert.equal(f.observations[1],f.observations[3]);
 const other=fixture('cached-home');await verifyFault(other.manifest,other.config,identity,other.transport);
 assert.notEqual(other.observations[1],f.observations[1]);
});
for(const mode of ['unchanged-home','unavailable-home','stale-canonical'])test('diagnose and stop once: '+mode,async()=>{
 const f=fixture(mode);
 await assert.rejects(verifyFault(f.manifest,f.config,identity,f.transport),error=>{
   assert.match(error.message,/expectedSha256/);assert.match(error.message,/actualSha256/);
   assert.match(error.message,/"path":"\/"/);assert.match(error.message,/"status":/);
   return true;
 });
 assert.equal(f.calls(),1);
});

test('isolated stale-cache case fails before expiry without retry',async()=>{
 const f=fixture('edge-cache',()=>20);
 await assert.rejects(verifyFault(f.manifest,f.config,identity,f.transport),/canonical/);
 assert.equal(f.calls(),1);
});
test('isolated settled-cache case passes one observation after fixed delay',async()=>{
 const f=fixture('edge-cache',()=>35);
 await verifyFault(f.manifest,f.config,identity,f.transport);
 assert.equal(f.calls(),8);
});

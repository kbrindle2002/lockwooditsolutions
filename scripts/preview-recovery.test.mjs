import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {OWNER} from './deployment-policy.mjs';
import {PREVIEW,previewApproval,validatePreviewApproval,validatePreviewUrl,previewCleanupCommand} from './preview-recovery-policy.mjs';
import {verifyPreview} from './verify-preview-recovery.mjs';
function fixture(){
 const context={repository:'kbrindle2002/lockwooditsolutions',environment:'lits-production',target:PREVIEW.name,commit:PREVIEW.commit,digest:PREVIEW.digest,run:'999',attempt:'1'};
 const settings={id:29526322689,name:'lits-production',can_admins_bypass:false,deployment_branch_policy:{protected_branches:false,custom_branch_policies:true},protection_rules:[{type:'required_reviewers',prevent_self_review:false,reviewers:[{type:'User',reviewer:{...OWNER}}]}]};
 const policies={total_count:1,branch_policies:[{name:'main',type:'branch'}]};
 const reviews=[{state:'approved',comment:previewApproval(context),user:{type:'User',...OWNER},environments:[{id:settings.id,name:settings.name}]}];
 return {context,settings,policies,reviews};
}
const check=f=>validatePreviewApproval(f.context,f.settings,f.policies,f.reviews);
test('exact owner, preview, retained identity and run accepted',()=>assert.match(check(fixture()),/verified/));
for(const [name,change] of Object.entries({target:f=>f.context.target='default',commit:f=>f.context.commit='a'.repeat(40),digest:f=>f.context.digest='a'.repeat(64),run:f=>f.context.run='1000',attempt:f=>f.context.attempt='2',owner:f=>f.reviews[0].user.id=1,bypass:f=>f.settings.can_admins_bypass=true,approval:f=>f.reviews[0].comment='APPROVE OWNER lits-production',rejection:f=>f.reviews.push({state:'rejected',environments:[{id:f.settings.id,name:f.settings.name}]}),branch:f=>f.policies.branch_policies[0].name='*'}))
 test(`rejects wrong ${name}`,()=>{const f=fixture();change(f);assert.throws(()=>check(f));});
const url='https://wonderful-pebble-079a29c10-recoverybbf72c1.eastus2.2.azurestaticapps.net/';
test('preview name meets Azure alphanumeric length rule',()=>{
  assert.match(PREVIEW.name,/^[a-zA-Z0-9]{1,16}$/);
  assert.equal(PREVIEW.name,'recoverybbf72c1');
});
test('retired hyphenated target cannot authorize or direct recovery',()=>{
  const f=fixture();f.reviews[0].comment=f.reviews[0].comment.replace('recoverybbf72c1','recovery-bbf72c1');
  assert.throws(()=>check(f));
  assert.throws(()=>validatePreviewUrl(url.replace('recoverybbf72c1','recovery-bbf72c1')));
  assert.throws(()=>previewCleanupCommand('recovery-bbf72c1'));
});
test('accepts only fixed preview hostname',()=>assert.equal(validatePreviewUrl(url),url.slice(0,-1)));
test('cleanup preparation is fixed to one named preview and explicit Azure target',()=>{
  const args=previewCleanupCommand(PREVIEW.name);
  assert.equal(args[args.indexOf('--environment-name')+1],PREVIEW.name);
  assert.equal(args[args.indexOf('--name')+1],'lits-website');
  assert.equal(args[args.indexOf('--subscription')+1],'11c0df7d-0040-485d-ad7f-1a48a8e0061f');
  for(const name of ['default','production','','other'])assert.throws(()=>previewCleanupCommand(name));
});
for(const bad of ['https://lockwooditsolutions.com/','https://wonderful-pebble-079a29c10.2.azurestaticapps.net/',url.replace('recoverybbf72c1','other'),url.replace('https:','http:'),url.replace('.net/','.net.evil.test/'),url+'path'])
 test(`rejects unsafe destination ${bad}`,()=>assert.throws(()=>validatePreviewUrl(bad)));
function httpFixture(mode='ok'){
 const data={'/':'home','/contact/':'contact','/404.html':'missing','/asset.js':'asset'};
 const manifest={files:Object.entries(data).map(([p,b])=>({path:'app'+(p==='/'?'/index.html':p==='/contact/'?'/contact/index.html':p),sha256:createHash('sha256').update(b).digest('hex')}))};
 const config={routes:[{route:'/old',redirect:'/contact/',statusCode:301}],globalHeaders:{'X-Content-Type-Options':'nosniff'}};
 const calls=[];
 async function transport(address,options){
  assert.ok(!options.method || options.method==='OPTIONS');assert.equal(options.redirect,'manual');calls.push(address);
  const u=new URL(address);let status=200,body=data[u.pathname],headers={'X-Content-Type-Options':'nosniff'};
  if(u.pathname==='/old'){status=301;headers.location='/contact/';}
  if(u.pathname==='/nonexistent-recovery-check'){status=404;body='missing';}
  if(u.pathname==='/api/contacts-create'){status=204;body='';}
  if(mode==='preview-tamper' && u.hostname===new URL(url).hostname && u.pathname==='/')body='bad';
  if(mode==='production-tamper' && u.hostname==='lockwooditsolutions.com')body='bad';
  if(mode==='api' && options.method==='OPTIONS')status=500;
  return {status,headers:new Headers(headers),arrayBuffer:async()=>Buffer.from(body||'')};
 }
 return {manifest,config,transport,calls};
}
test('mocked preview and production verification never posts or emails',async()=>{const f=httpFixture();const r=await verifyPreview(url,f.manifest,f.config,f.transport);assert.equal(r.emailSent,false);assert.equal(r.previewFiles,3);});
for(const mode of ['preview-tamper','production-tamper','api'])test(`verification rejects ${mode}`,async()=>{const f=httpFixture(mode);await assert.rejects(verifyPreview(url,f.manifest,f.config,f.transport));});
test('production URL rejected before any HTTP call',async()=>{const f=httpFixture();await assert.rejects(verifyPreview('https://lockwooditsolutions.com/',f.manifest,f.config,f.transport));assert.equal(f.calls.length,0);});

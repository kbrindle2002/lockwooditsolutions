import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {validateStaticConfig} from './static-config.mjs';
test('rejects Azure trailing-slash duplicate regression',()=>assert.throws(()=>validateStaticConfig({routes:[{route:'/services/projects-advisory/'},{route:'/services/projects-advisory'}]}),/Duplicate/));
test('rejects identical and case-normalized duplicates',()=>{
  for(const path of ['/a','/A/']) assert.throws(()=>validateStaticConfig({routes:[{route:'/a'},{route:path}]}));
});
test('distinct wildcard routes remain valid',()=>assert.doesNotThrow(()=>validateStaticConfig({routes:[{route:'/pricing'},{route:'/pricing/*'}]})));
test('fixed source keeps the three legacy redirects once each',()=>{
  const config=JSON.parse(readFileSync(new URL('../staticwebapp.config.json',import.meta.url)));
  validateStaticConfig(config);
  for(const [route,target] of [['projects-advisory','it-consulting'],['network-infrastructure','network-support'],['managed-it','technical-support']]) {
    const rules=config.routes.filter(r=>r.route.replace(/\/$/,'')===`/services/${route}`);
    assert.equal(rules.length,1);assert.equal(rules[0].redirect,`/services/${target}/`);assert.equal(rules[0].statusCode,301);
  }
});

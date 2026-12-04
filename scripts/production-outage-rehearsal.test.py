"""Offline workflow and failure matrix. Provider execution is prohibited."""
import sys
sys.dont_write_bytecode = True
import copy
import importlib.util
import itertools
from pathlib import Path
import socket
import subprocess
import unittest
import yaml

def denied(*a, **k): raise AssertionError('Live service or subprocess prohibited')
socket.socket = socket.create_connection = subprocess.run = subprocess.Popen = denied
spec = importlib.util.spec_from_file_location('timing', Path(__file__).with_name('production-rehearsal-timing.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
ROOT = Path(__file__).resolve().parents[1]
CONDITION = "vars.LITS_PRODUCTION_RECOVERY_REHEARSAL_ENABLED == 'true' && vars.LITS_DEPLOYMENT_ENABLED == 'false' && vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'false' && github.ref == 'refs/heads/main'"
def validate(w):
    assert set(w['on']) == {'workflow_dispatch'}
    assert w['concurrency'] == {'group':'lockwood-artifact-upload','cancel-in-progress':'false'}
    j = w['jobs']['rehearsal']
    assert j['if'] == CONDITION
    assert j['environment'] == 'lits-production'
    steps=j['steps']; ids={s['id']:s for s in steps if 'id' in s}
    assert [s['id'] for s in steps if 'id' in s] == ['clock','fault','observed','restore','verified']
    assert any(s.get('run') == 'test "$GITHUB_RUN_ATTEMPT" = 1' for s in steps[:steps.index(ids['clock'])])
    assert any('check-deployment-gate.mjs' in s.get('run','') for s in steps[:steps.index(ids['clock'])])
    uploads=[s for s in steps if s.get('uses','').startswith('Azure/')]
    assert uploads == [ids['fault'],ids['restore']]
    for name,folder,timeout in [('fault','fault',2),('restore','release',5)]:
        s=ids[name]
        assert s['uses']=='Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1'
        assert s['timeout-minutes']==str(timeout) and s['continue-on-error']=='true'
        assert s['with']=={'azure_static_web_apps_api_token':'${{ secrets.LITS_SWA_DEPLOYMENT_TOKEN }}',
            'action':'upload','app_location':folder+'/app','api_location':folder+'/api',
            'output_location':'','skip_app_build':'true','skip_api_build':'true','production_branch':'main'}
    for name in ['restore','verified']:
        assert ids[name]['if']=="${{ always() && steps.clock.outcome == 'success' }}"
    assert steps[-1]['if']==ids['restore']['if']
    assert steps[-1]['run']=='python scripts/production-rehearsal-timing.py finish'
    assert ids['observed']['run']=='node scripts/verify-production-fault.mjs'
    waits=[s for s in steps if s.get('run')=='python scripts/production-rehearsal-timing.py settle']
    assert len(waits)==2
    assert steps.index(ids['fault']) < steps.index(waits[0]) < steps.index(ids['observed'])
    assert steps.index(ids['restore']) < steps.index(waits[1]) < steps.index(ids['verified'])
    assert waits[0]['if']=="${{ success() && steps.fault.outcome == 'success' }}"
    assert waits[1]['if']=="${{ always() && steps.restore.outcome == 'success' }}"
    assert all(s['timeout-minutes']=='1' for s in waits)

class Tests(unittest.TestCase):
    def workflow(self): return yaml.load((ROOT/'.github/workflows/production-outage-rehearsal.yml').read_text(),Loader=yaml.BaseLoader)
    def test_workflow(self): validate(self.workflow())
    def test_settling_is_one_fixed_delay_without_live_sleep(self):
        calls=[];t.settle(calls.append)
        self.assertEqual(calls,[35])
        # Both fixed delays remain included in the existing elapsed time budget.
        self.assertTrue(t.result(38.458+2*calls[0],*(['success']*4))['passed'])
    def test_settling_cannot_be_removed_or_reordered(self):
        w=self.workflow();steps=w['jobs']['rehearsal']['steps']
        wait=next(s for s in steps if s.get('run')=='python scripts/production-rehearsal-timing.py settle')
        steps.remove(wait)
        with self.assertRaises(AssertionError):validate(w)
    def test_enable_condition_matrix(self):
        expression=self.workflow()['jobs']['rehearsal']['if']
        count=0
        for rehearsal,production,preview,ref in itertools.product(
                ['true','false','',None],['true','false','',None],
                ['true','false','',None],['refs/heads/main','refs/heads/other','refs/pull/1/merge']):
            translated=expression
            for name,value in [('vars.LITS_PRODUCTION_RECOVERY_REHEARSAL_ENABLED',rehearsal),
                    ('vars.LITS_DEPLOYMENT_ENABLED',production),
                    ('vars.LITS_PREVIEW_REHEARSAL_ENABLED',preview),('github.ref',ref)]:
                translated=translated.replace(name,repr(value))
            actual=eval(translated.replace('&&','and'),{'__builtins__':{}},{})
            self.assertEqual(actual,rehearsal=='true' and production==preview=='false' and ref=='refs/heads/main')
            count+=1
        self.assertEqual(count,192)
    def test_owner_and_exact_release_gate(self):
        steps=self.workflow()['jobs']['rehearsal']['steps']
        gate=next(s for s in steps if 'check-deployment-gate.mjs' in s.get('run',''))
        self.assertEqual(gate['run'],'env GITHUB_SHA=bbf72c1930dff37a0b092710f1303152948f1940 node scripts/check-deployment-gate.mjs')
        self.assertEqual(gate['env']['LITS_ENVIRONMENT'],'lits-production')
        self.assertEqual(gate['env']['LITS_MANIFEST_SHA256'],'5e53488d3d34094fd5978adec2596354741c1aec9277ef4c25e0d5a741b48fde')
        self.assertTrue(any(s.get('run')=='python scripts/prepare-production-recovery.py rollback-input/validated-site-47319023576-1.zip release' for s in steps))
    def test_rejects_unsafe_mutations(self):
        for name,field,value in [('restore','if',"${{ success() }}"),('fault','timeout-minutes','15'),('restore','continue-on-error','false')]:
            w=self.workflow();next(s for s in w['jobs']['rehearsal']['steps'] if s.get('id')==name)[field]=value
            with self.assertRaises(AssertionError): validate(w)
        w=self.workflow();w['jobs']['rehearsal']['if']='true'
        with self.assertRaises(AssertionError):validate(w)
    def test_timing_boundaries(self):
        for elapsed,passed,escalate in [(299,True,False),(300,True,False),(301,False,False),(599,False,False),(600,False,True)]:
            r=t.result(elapsed,*(['success']*4));self.assertEqual((r['passed'],r['escalate']),(passed,escalate))
        with self.assertRaises(ValueError):t.result(-1,*(['success']*4))
    def test_failure_matrix(self):
        for index in range(4):
            for outcome in ['failure','cancelled','skipped']:
                outcomes=['success']*4;outcomes[index]=outcome;r=t.result(90,*outcomes)
                self.assertFalse(r['passed']);self.assertEqual(r['escalate'],index>=2)
                if index>=2:self.assertIn('No automatic retry',r['response'])
    def test_original_locks(self):
        for file,job in [('production-recovery-rehearsal.yml','restore'),('rollback.yml','rollback'),('azure-static-web-apps.yml','close_preview')]:
            w=yaml.load((ROOT/'.github/workflows'/file).read_text(),Loader=yaml.BaseLoader)
            self.assertTrue(w['jobs'][job]['if'].startswith('false &&'))

if __name__=='__main__':unittest.main()

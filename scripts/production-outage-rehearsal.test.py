"""Offline workflow and failure matrix. Provider execution is prohibited."""
import sys
sys.dont_write_bytecode = True
import copy
import importlib.util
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
def validate(w):
    assert set(w['on']) == {'workflow_dispatch'}
    assert w['concurrency'] == {'group':'lockwood-artifact-upload','cancel-in-progress':'false'}
    j = w['jobs']['rehearsal']
    assert j['if'] == "false && vars.LITS_PRODUCTION_RECOVERY_REHEARSAL_ENABLED == 'true' && vars.LITS_DEPLOYMENT_ENABLED == 'false' && vars.LITS_PREVIEW_REHEARSAL_ENABLED == 'false' && github.ref == 'refs/heads/main'"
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

class Tests(unittest.TestCase):
    def workflow(self): return yaml.load((ROOT/'.github/workflows/production-outage-rehearsal.yml').read_text(),Loader=yaml.BaseLoader)
    def test_workflow(self): validate(self.workflow())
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

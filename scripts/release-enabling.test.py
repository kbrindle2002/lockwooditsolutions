"""Offline checks for the exact production-only GitHub condition; never contacts services."""
import itertools
from pathlib import Path
import socket
import unittest
import yaml

def denied(*args, **kwargs):
    raise AssertionError('Network prohibited in release condition tests')
socket.socket = denied
socket.create_connection = denied

ROOT = Path(__file__).resolve().parents[1]
W = yaml.load((ROOT/'.github/workflows/azure-static-web-apps.yml').read_text(), Loader=yaml.BaseLoader)
R = yaml.load((ROOT/'.github/workflows/rollback.yml').read_text(), Loader=yaml.BaseLoader)
EXPECTED = "vars.LITS_DEPLOYMENT_ENABLED == 'true' && github.event_name == 'push' && github.ref == 'refs/heads/main'"

class Tests(unittest.TestCase):
    def test_exact_expression_and_trigger_matrix(self):
        expression = ' '.join(W['jobs']['deploy']['if'].split())
        self.assertEqual(expression, EXPECTED)
        for enabled,event,ref in itertools.product(['false','true','',None],
                ['push','pull_request','workflow_dispatch'], ['refs/heads/main','refs/heads/other','refs/pull/1/merge']):
            # Evaluate only the previously allowlisted expression with literal context values.
            translated = expression.replace('vars.LITS_DEPLOYMENT_ENABLED',repr(enabled)).replace(
                'github.event_name',repr(event)).replace('github.ref',repr(ref)).replace('&&','and')
            actual = eval(translated, {'__builtins__': {}}, {})
            self.assertEqual(actual, enabled=='true' and event=='push' and ref=='refs/heads/main')
            if enabled != 'true': self.assertFalse(actual)

    def test_other_jobs_remain_locked(self):
        self.assertTrue(W['jobs']['close_preview']['if'].startswith('false &&'))
        self.assertTrue(R['jobs']['rollback']['if'].startswith('false &&'))

    def test_owner_and_package_gates_precede_upload(self):
        job=W['jobs']['deploy']
        self.assertEqual(job['needs'],'validate')
        self.assertEqual(W['jobs']['validate']['needs'],'rollback-checks')
        self.assertEqual(job['environment']['name'], "${{ github.event_name == 'push' && 'lits-production' || 'lits-preview' }}")
        steps=job['steps']; commands=[s.get('run','') for s in steps]
        self.assertIn('node scripts/check-deployment-gate.mjs',commands)
        self.assertIn('node scripts/release-artifact.mjs verify',commands)
        self.assertEqual(steps[-1]['uses'],'Azure/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1')
        self.assertEqual(steps[-1]['with']['skip_app_build'],'true')
        self.assertEqual(steps[-1]['with']['skip_api_build'],'true')
        verifier=next(s for s in steps if s.get('run')=='node scripts/release-artifact.mjs verify')
        self.assertEqual(verifier['env']['EXPECTED_COMMIT'],'${{ github.sha }}')

if __name__=='__main__': unittest.main()

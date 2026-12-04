"""Local timing and failure response only; never retries or calls providers."""
import json
import os
from pathlib import Path
import sys
import time

STATE = Path('rehearsal-clock.json')
SETTLE_SECONDS = 35  # Observed public homepage max-age=30 plus five seconds margin.

def settle(sleeper=time.sleep):
    # A fixed pre-observation delay, not a retry loop or an availability guarantee.
    sleeper(SETTLE_SECONDS)

def result(elapsed, fault, observed, restore, verified):
    if elapsed < 0:
        raise ValueError('Clock moved backwards')
    recovered = restore == verified == 'success'
    passed = recovered and fault == observed == 'success' and elapsed <= 300
    return {'elapsedSeconds': round(elapsed, 3), 'targetSeconds': 300,
            'escalationSeconds': 600, 'recovered': recovered,
            'passed': passed, 'escalate': not recovered or elapsed >= 600,
            'response': ('Production verified healthy; no further uploads.' if recovered else
                'STOP: recovery unconfirmed. Owner must assess production immediately. '
                'No automatic retry, credential change, email, or other deployment. '
                'Further recovery writes require separate owner authorization.'),
            'limits': 'Timing starts before fault upload; 10 minutes is an escalation threshold, '
                'not a downtime guarantee. Runner loss or cancellation can prevent restoration and reporting.'}

if __name__ == '__main__':
    if sys.argv[1:] == ['start']:
        if os.environ.get('GITHUB_RUN_ATTEMPT') != '1':
            raise ValueError('Rehearsal retries prohibited')
        with STATE.open('x') as f:
            json.dump({'started': time.monotonic(), 'run': os.environ['GITHUB_RUN_ID'],
                       'attempt': os.environ['GITHUB_RUN_ATTEMPT']}, f)
    elif sys.argv[1:] == ['settle']:
        settle()
    elif sys.argv[1:] == ['finish']:
        state = json.loads(STATE.read_text())
        if state['run'] != os.environ['GITHUB_RUN_ID'] or state['attempt'] != '1' or os.environ['GITHUB_RUN_ATTEMPT'] != '1':
            raise ValueError('Timing run mismatch or forbidden retry')
        r = result(time.monotonic()-state['started'], *(os.environ[k] for k in
            ['FAULT_OUTCOME','OBSERVED_OUTCOME','RESTORE_OUTCOME','VERIFY_OUTCOME']))
        print(json.dumps(r, indent=2))
        sys.exit(0 if r['passed'] else 1)
    else:
        raise ValueError('Expected start, settle or finish')

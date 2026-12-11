"""Exercise the host runtime switch with a fake Docker/systemd boundary."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHIM = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['TRACE'], 'a') as out: out.write(json.dumps([name, *args]) + '\n')
state_path = Path(os.environ['STATE'])
state = json.loads(state_path.read_text())
code = 0
if name == 'docker':
    if args[:2] == ['container','inspect']:
        code = 0 if args[2] in state else 1
    elif args[0] == 'rename':
        state[args[2]] = state.pop(args[1])
    elif args[0] == 'run':
        state[args[args.index('--name')+1]] = True
    elif args[:2] == ['rm','-f']:
        for item in args[2:]: state.pop(item, None)
    elif args[0] == 'exec' and 'redis-cli' in args: print('PONG')
    elif args[0] == 'exec' and 'inspect' in args: code = int(os.environ.get('FAIL_WORKER','0'))
    elif args[0] == 'inspect': print('true')
state_path.write_text(json.dumps(state))
sys.exit(code)
'''


class WorkerDeploymentTests(unittest.TestCase):
    def run_deployment(self, fail=False):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for name in ('docker','systemctl','curl','sleep'):
                path = folder/name; path.write_text(SHIM); path.chmod(0o755)
            (folder/'env').write_text('TENDERGURU_DB=/data/tenderguru.sqlite3\n')
            (folder/'state').write_text(json.dumps({'tenderguru-worker': True, 'tenderguru-beat': True}))
            env = dict(os.environ, PATH=str(folder)+':'+os.environ['PATH'], TRACE=str(folder/'trace'),
                       STATE=str(folder/'state'), TENDERGURU_ENVFILE=str(folder/'env'),
                       TENDERGURU_WORKER_LOCK=str(folder/'lock'), FAIL_WORKER=str(int(fail)))
            result = subprocess.run(['bash',str(ROOT/'infrastructure/start-workers.sh')],env=env,
                                    capture_output=True,text=True,timeout=25)
            trace = [json.loads(line) for line in (folder/'trace').read_text().splitlines()]
            state = json.loads((folder/'state').read_text())
            return result, trace, state

    def test_success_reuses_api_mounts_and_keeps_redis_private(self):
        result, trace, state = self.run_deployment()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('WORKERS_OK',result.stdout)
        runs = [line for line in trace if line[:2] == ['docker','run']]
        self.assertEqual(len(runs),3)
        for line in runs:
            self.assertNotIn('-p',line)
            if 'tenderguru-redis' not in line:
                self.assertIn('--volumes-from',line)
                self.assertIn('tenderguru:rw',line)
        self.assertIn(['systemctl','disable','tenderguru-sync.timer'],trace)
        self.assertIn('tenderguru-worker',state)
        self.assertIn('tenderguru-beat',state)

    def test_failed_worker_restores_both_previous_containers_and_timer(self):
        result, trace, state = self.run_deployment(fail=True)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn('WORKERS_OK',result.stdout)
        self.assertIn('restoring previous collectors',result.stderr)
        self.assertIn(['systemctl','start','tenderguru-sync.timer'],trace)
        self.assertIn('tenderguru-worker',state)
        self.assertIn('tenderguru-beat',state)
        self.assertFalse(any('previous-' in name for name in state))

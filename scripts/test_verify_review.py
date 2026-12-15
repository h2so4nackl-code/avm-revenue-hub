import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parent / 'verify_review.py'
PAYLOAD = b'unit-test-payload'


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p = self.root / 'proof.txt'
        self.p.write_bytes(PAYLOAD)
        self.record = {
            'schema':'avm-example-review/v1', 'project':'fixture', 'version':'3.0.0',
            'sdk_baseline':'0.6.8', 'recorded_from_commit':'a'*40,
            'files':[{'path':self.p.name, 'role':'prior evidence', 'bytes':len(PAYLOAD), 'sha256':hashlib.sha256(PAYLOAD).hexdigest()}],
        }
        self.manifest = self.root/'REVIEW-MANIFEST.json'

    def cli(self, rewrite=True):
        if rewrite:
            self.manifest.write_text(json.dumps(self.record))
        return subprocess.run([sys.executable,str(CLI),'--root',str(self.root),'--format','json'],capture_output=True,check=False,text=True)

    def test_check_published_source_tree(self):
        run = subprocess.run([sys.executable,str(CLI),'--format','json'],capture_output=True,check=False,text=True)
        self.assertEqual(run.returncode,0,run.stdout + run.stderr)
        self.assertEqual(json.loads(run.stdout)['version'],'3.0.0')

    def test_success_and_deterministic(self):
        first=self.cli()
        self.assertEqual(first.returncode,0,first.stderr)
        self.assertEqual(first.stdout,self.cli().stdout)
        self.assertEqual(json.loads(first.stdout)['scope'],'byte-integrity-only')

    def test_modified_same_size(self):
        self.p.write_bytes(b'X'+PAYLOAD[1:])
        run=self.cli()
        self.assertEqual(run.returncode,1)
        self.assertEqual(json.loads(run.stdout)['files'][0]['status'],'different')

    def test_absent(self):
        self.p.unlink()
        run=self.cli()
        self.assertEqual(run.returncode,1)
        self.assertEqual(json.loads(run.stdout)['files'][0]['status'],'missing')

    def test_symlink(self):
        self.p.unlink()
        self.p.symlink_to('/no-such-review-file')
        run=self.cli()
        self.assertEqual(run.returncode,1)
        self.assertEqual(json.loads(run.stdout)['files'][0]['status'],'not-regular')

    def test_bad_path(self):
        self.record['files'][0]['path']='other/../proof.txt'
        self.assertEqual(self.cli().returncode,2)

    def test_duplicates(self):
        self.record['files'].append(copy.deepcopy(self.record['files'][0]))
        self.assertEqual(self.cli().returncode,2)

    def test_duplicate_json_key(self):
        self.manifest.write_text('{"schema":"other","schema":"avm-example-review/v1"}')
        self.assertEqual(self.cli(rewrite=False).returncode,2)

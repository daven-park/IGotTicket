import copy
import hashlib
import importlib.util
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
CHART=ROOT/'deploy/helm/virtual-room'
PROFILE=CHART/'files/phase7-request-profile.json'
VALUES=ROOT/'deploy/envs/dev/virtual-room-values.yaml'
ROLLBACK=CHART/'files/phase7-numeric-rollback.json'
spec=importlib.util.spec_from_file_location('numeric_values_env',ROOT/'scripts/load/prepare-phase7-environment.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)


class NumericValuesTests(unittest.TestCase):
    def test_profile_and_dev_values_match_verified_publication(self):
        profile=json.loads(PROFILE.read_text())
        publications=[json.loads(path.read_text()) for path in
            (ROOT/'docs/evidence/phase7-single-pod').glob('*/publication-summary.json')]
        matches=[value for value in publications if value.get('diagnostic_image')==profile['diagnostic_image']]
        self.assertEqual(len(matches),1)
        pub=matches[0]
        for key in ('passed','pushed','manifest_hash_verified','pulled_artifact_verified'):
            self.assertIs(pub[key],True)
        for key in ('diagnostic_image','backend_source_revision','backend_app_jar_sha256','java_agent_sha256','numeric'):
            self.assertEqual(profile[key],pub[key])
        self.assertEqual(profile['image_source_revision'],pub['source_revision'])
        self.assertIn('image: '+profile['diagnostic_image'],VALUES.read_text())
        self.assertIn('  numericEnabled: true\n',VALUES.read_text())
    def test_rollback_integrity_and_exact_old_profile_admission(self):
        rollback=json.loads(ROLLBACK.read_text())
        self.assertEqual(rollback['baseline_revision'],'9ea77847b502a4839c5fb75a0b9bf9f1ed8a7743')
        for path,entry in rollback['files'].items():
            self.assertEqual(hashlib.sha256(entry['contents'].encode()).hexdigest(),entry['sha256'])
        previous=json.loads(rollback['files']['deploy/helm/virtual-room/files/phase7-request-profile.json']['contents'])
        self.assertNotIn('numeric',previous)
        self.assertTrue(previous['request_diagnostics_enabled'])
        self.assertEqual(p.diagnostic_profile(previous['diagnostic_image'])['app_sha256'],previous['backend_app_jar_sha256'])
        self.assertIsNone(p.diagnostic_profile(previous['diagnostic_image'].split('@')[0]))
        self.assertIsNone(p.diagnostic_profile(previous['diagnostic_image']+'x'))
    def test_damaged_rollback_cannot_admit_old_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);files=root/'deploy/helm/virtual-room/files';files.mkdir(parents=True)
            for name in ('phase7-tools.lock.json','phase7-request-profile.json','phase7-numeric-rollback.json'):
                shutil.copyfile(CHART/'files'/name,files/name)
            rollback=json.loads(ROLLBACK.read_text());profile_path='deploy/helm/virtual-room/files/phase7-request-profile.json'
            previous=json.loads(rollback['files'][profile_path]['contents'])
            for mutation in ('sha','content','path','numeric'):
                value=copy.deepcopy(rollback)
                if mutation=='sha':value['files'][profile_path]['sha256']='0'*64
                if mutation=='content':value['files'][profile_path]['contents']+=' '
                if mutation=='path':value['files']['unexpected']=value['files'].pop(profile_path)
                if mutation=='numeric':
                    old=json.loads(value['files'][profile_path]['contents']);old['numeric']={}
                    text=json.dumps(old);value['files'][profile_path]={'contents':text,'sha256':hashlib.sha256(text.encode()).hexdigest()}
                (files/'phase7-numeric-rollback.json').write_text(json.dumps(value))
                with self.subTest(mutation=mutation),patch.object(p,'ROOT',root):
                    self.assertIsNone(p.diagnostic_profile(previous['diagnostic_image']))


@unittest.skipUnless(shutil.which('helm'),'helm required')
class NumericRenderTests(unittest.TestCase):
    def render(self,chart=CHART,values=VALUES,*extra):
        # Numeric template comparisons vary profile bytes intentionally. The
        # active guard's exact target/source binding is tested separately.
        return subprocess.run(['helm','template','virtual-room-dev',str(chart),'-n','virtual-room-dev','-f',str(values),
            '--set','phase7RolloutGuard.enabled=false',*extra],capture_output=True,text=True)
    def documents(self,text):
        # Helm separators retain full object text; no PyYAML dependency needed.
        result={}
        for doc in text.split('---\n'):
            if not doc.strip():continue
            source=next(line for line in doc.splitlines() if line.startswith('# Source:'))
            key=(source,re.search(r'^kind: (.+)$',doc,re.M)[1],re.search(r'^metadata:\n  name: (.+)$',doc,re.M)[1])
            self.assertNotIn(key,result);result[key]=doc
        return result
    def test_only_expected_backend_runtime_fields_change_and_rollback_is_exact(self):
        rollback=json.loads(ROLLBACK.read_text())
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);chart=root/'chart';shutil.copytree(CHART,chart)
            values=root/'old-values.yaml';values.write_text(rollback['files']['deploy/envs/dev/virtual-room-values.yaml']['contents'])
            (chart/'files/phase7-request-profile.json').write_text(rollback['files']['deploy/helm/virtual-room/files/phase7-request-profile.json']['contents'])
            old=self.render(chart,values);new=self.render();self.assertEqual(old.returncode,0,old.stderr);self.assertEqual(new.returncode,0,new.stderr)
            before,after=self.documents(old.stdout),self.documents(new.stdout)
            self.assertEqual(set(before),set(after))
            changed=[name for name in before if before[name]!=after[name]]
            self.assertEqual(changed,[('# Source: virtual-room/templates/backend.yaml','Deployment','virtual-room-dev-backend')])
            old_profile=json.loads(rollback['files']['deploy/helm/virtual-room/files/phase7-request-profile.json']['contents'])
            new_profile=json.loads(PROFILE.read_text())
            # Normalize only the intended image/profile/JVM/numeric-env/mount/volume edits.
            actual=after[changed[0]].replace(new_profile['diagnostic_image'],old_profile['diagnostic_image'])
            actual=actual.replace('value: dev\n','value: production\n')
            actual=actual.replace(p.numeric_contract.options(new_profile['numeric']),p.numeric_contract.AGENT_OPTIONS)
            actual=actual.replace('            - name: PHASE7_NUMERIC_ENABLED\n              value: "true"\n            - name: PHASE7_NUMERIC_REPOSITORY\n              value: /var/lib/phase7-jfr/repository\n','')
            actual=actual.replace('            - name: phase7-jfr\n              mountPath: /var/lib/phase7-jfr\n','')
            actual=actual.replace('        - name: phase7-jfr\n          emptyDir:\n            sizeLimit: 32Mi\n','')
            self.assertEqual(actual,before[changed[0]])
            # Exact previous template is also pinned to the repository baseline content hash.
            self.assertEqual(hashlib.sha256(values.read_bytes()).hexdigest(),rollback['files']['deploy/envs/dev/virtual-room-values.yaml']['sha256'])
            again=self.render(chart,values);self.assertEqual(again.stdout,old.stdout)
    def test_bounded_profile_changes_only_the_exact_jvm_option(self):
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(CHART,chart)
            # Build the historical schema2 explicitly instead of assuming the
            # currently published dev profile still uses legacy JVM options.
            profile=json.loads(PROFILE.read_text());profile['numeric']['schema_version']=2
            path=chart/'files/phase7-request-profile.json';path.write_text(json.dumps(profile))
            baseline=self.render(chart);self.assertEqual(baseline.returncode,0,baseline.stderr)
            self.assertIn(p.numeric_contract.LEGACY_OPTIONS,baseline.stdout)
            self.assertNotIn(',maxchunksize=',baseline.stdout)
            profile['numeric']['schema_version']=3;path.write_text(json.dumps(profile))
            bounded=self.render(chart);self.assertEqual(bounded.returncode,0,bounded.stderr)
            self.assertIn(p.numeric_contract.OPTIONS,bounded.stdout)
            self.assertEqual(bounded.stdout.replace(p.numeric_contract.OPTIONS,p.numeric_contract.LEGACY_OPTIONS),baseline.stdout)

    def test_bad_numeric_contracts_and_digest_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(CHART,chart)
            path=chart/'files/phase7-request-profile.json';baseline=json.loads(PROFILE.read_text())
            for key,value in [('repository','/tmp/public'),('schema_version',1),('schema_version','3'),('schema_version',2.5),('schema_version',True),('extra','PRIVATE-CANARY'),('spring_profile','production'),('enabled',False),('entrypoint_sha256','bad')]:
                profile=copy.deepcopy(baseline);profile['numeric'][key]=value;path.write_text(json.dumps(profile))
                with self.subTest(key=key):self.assertNotEqual(self.render(chart).returncode,0)
            path.write_text(json.dumps(baseline))
            for args in [('phase7Tracing.numericEnabled=false',),('phase7Tracing.enabled=false',),('phase7Tracing.requestDiagnosticsEnabled=false',),('backend.replicas=2',),('backend.image='+baseline['diagnostic_image'].split('@')[0],)]:
                self.assertNotEqual(self.render(chart,VALUES,'--set',args[0]).returncode,0)

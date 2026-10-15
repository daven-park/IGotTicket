import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[3]
s=importlib.util.spec_from_file_location('entrypoint_contract',ROOT/'scripts/load/phase7-numeric-contract.py')
c=importlib.util.module_from_spec(s);s.loader.exec_module(c)


class EntryPointTests(unittest.TestCase):
    def run_entrypoint(self, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            java=Path(tmp)/'java';java.write_text('#!/bin/sh\nexit 42\n');java.chmod(0o700)
            env=dict(PATH=tmp+os.pathsep+os.environ['PATH'],PHASE7_NUMERIC_ENABLED='true',
                SPRING_PROFILES_ACTIVE='dev',PHASE7_NUMERIC_REPOSITORY=c.REPOSITORY,JAVA_TOOL_OPTIONS=c.OPTIONS)
            env.update(changes)
            return subprocess.run(['sh',str(ROOT/'backend/phase7-entrypoint.sh')],env=env,capture_output=True,text=True,timeout=3)

    def test_options_rejected_before_repository_creation_without_echo(self):
        for options in (c.LEGACY_OPTIONS,c.OPTIONS+' '+c.OPTIONS,c.OPTIONS+',stackdepth=128',
                        c.OPTIONS.replace('1m','12m'),c.OPTIONS.replace(c.REPOSITORY,'/tmp/PRIVATE-CANARY')):
            result=self.run_entrypoint(JAVA_TOOL_OPTIONS=options)
            self.assertEqual(result.returncode,70);self.assertEqual(result.stderr,'numeric_options_rejected\n')
        for extra in ('JDK_JAVA_OPTIONS','_JAVA_OPTIONS'):
            result=self.run_entrypoint(**{extra:'PRIVATE-CANARY'})
            self.assertEqual(result.returncode,70);self.assertNotIn('PRIVATE-CANARY',result.stderr)

    def test_profile_path_and_default_off_contract(self):
        for changes,code in ((dict(SPRING_PROFILES_ACTIVE='production'),'numeric_profile_rejected'),
                             (dict(PHASE7_NUMERIC_REPOSITORY='/tmp/PRIVATE-CANARY'),'numeric_repository_rejected')):
            result=self.run_entrypoint(**changes);self.assertEqual(result.returncode,70)
            self.assertEqual(result.stderr,code+'\n')
        result=self.run_entrypoint(PHASE7_NUMERIC_ENABLED='false',JAVA_TOOL_OPTIONS='PRIVATE-CANARY')
        self.assertEqual(result.returncode,42);self.assertEqual(result.stderr,'')

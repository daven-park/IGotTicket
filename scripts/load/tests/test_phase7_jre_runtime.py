import importlib.util
from pathlib import Path
import json
import unittest

s=importlib.util.spec_from_file_location('jre_runtime_test',Path(__file__).parents[1]/'phase7-jre-runtime.py')
p=importlib.util.module_from_spec(s);s.loader.exec_module(p)
RELEASE='JAVA_VERSION="21.0.12.1"\nJAVA_RUNTIME_VERSION="21.0.12.1+1-LTS"\nIMPLEMENTOR="Eclipse Adoptium"\nOS_ARCH="x86_64"\nOS_NAME="Linux"\nIGNORED="PRIVATE-CANARY"\n'


class JreRuntimeTests(unittest.TestCase):
    def test_selected_release_fields_are_strict_without_exporting_unselected_content(self):
        result=p.release_metadata(RELEASE)
        self.assertEqual(result['java_version'],'21.0.12.1')
        self.assertNotIn('PRIVATE-CANARY',json.dumps(result))
        for value in (RELEASE+'JAVA_VERSION="21.0.12.1"\n',RELEASE.replace('21.0.12.1','PRIVATE-CANARY'),
                      RELEASE.replace('x86_64','aarch64'),RELEASE.replace('OS_NAME="Linux"\n',''), 'x'*32769):
            with self.assertRaisesRegex(ValueError,'fixture_jre_release_rejected'):p.release_metadata(value)

    def test_metadata_jvm_strips_all_injected_agent_and_flight_recorder_options(self):
        commands=[]
        def command(args):
            commands.append(args)
            if 'cat' in args:return RELEASE
            if 'sha256sum' in args:return '\n'.join('a'*64+'  '+path for path in p.FILES)
            self.assertEqual(args,p.module_command('phase7-local-1234abcd-app'))
            return 'java.base@21.0.12.1\njdk.jfr@21.0.12.1\n'
        result=p.runtime_metadata('phase7-local-1234abcd-app',command)
        self.assertTrue(result['jfr_module_present'])
        self.assertEqual(commands[-1][3:],['env','-u','JAVA_TOOL_OPTIONS','-u','JDK_JAVA_OPTIONS','-u','_JAVA_OPTIONS','java','--list-modules'])
        self.assertNotIn('PRIVATE-CANARY',json.dumps(result))
        with self.assertRaises(ValueError):p.module_command('PRIVATE-CANARY')

    def test_missing_module_and_wrong_checksum_path_fail_without_raw_text(self):
        def command(args):
            if 'cat' in args:return RELEASE
            if 'sha256sum' in args:return '\n'.join('a'*64+'  '+path for path in p.FILES)
            return 'java.base@21.0.12.1\nPRIVATE-CANARY'
        with self.assertRaisesRegex(ValueError,'fixture_jre_modules_rejected'):p.runtime_metadata('phase7-local-1234abcd-app',command)
        def wrong_path(args):
            if 'cat' in args:return RELEASE
            return 'a'*64+'  /PRIVATE-CANARY\n'+'b'*64+'  '+p.FILES[1]
        with self.assertRaisesRegex(ValueError,'fixture_jre_checksum_rejected'):p.runtime_metadata('phase7-local-1234abcd-app',wrong_path)

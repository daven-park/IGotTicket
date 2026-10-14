import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('phase7_image', Path(__file__).parents[1] / 'build-phase7-observe-image.py')
b = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b)


class ImageBuildTests(unittest.TestCase):
    def test_cli_command_failure_preserves_stage_and_fixed_details_without_raw_output(self):
        import contextlib
        import io
        import json
        import subprocess
        error = subprocess.CalledProcessError(1, ['PRIVATE-COMMAND'], stderr=b'Forbidden PRIVATE-SENTINEL')
        error.image_build_stage = 'build'
        output = io.StringIO()
        with patch.object(b, 'build', side_effect=error), patch('sys.argv', ['build', '--jar', 'input', '--agent', 'input', '--source-revision', 'a' * 40]), contextlib.redirect_stdout(output):
            self.assertEqual(b.main(), 2)
        result = json.loads(output.getvalue())
        self.assertEqual(result['failure_stage'], 'build')
        self.assertEqual(result['diagnostic']['returncode'], 1)
        self.assertIn('permission_denied', result['diagnostic']['stderr_indicators'])
        self.assertNotIn('PRIVATE', output.getvalue())

    def test_mac_and_unreviewed_agent_fail_before_docker(self):
        with patch.object(b.platform, 'system', return_value='Darwin'), patch.object(b.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'vm_required'):
                b.build(Path('absent'), Path('absent'), 'a' * 40)
            run.assert_not_called()
        with tempfile.TemporaryDirectory() as d:
            jar, agent = Path(d) / 'app', Path(d) / 'agent'
            jar.write_bytes(b'jar')
            agent.write_bytes(b'unreviewed')
            with patch.object(b.platform, 'system', return_value='Linux'), patch.object(b.platform, 'machine', return_value='x86_64'), patch.object(b.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'agent_checksum_mismatch'):
                    b.build(jar, agent, 'a' * 40)
                run.assert_not_called()

    def test_context_cleanup_on_build_failure_and_no_push_option(self):
        import json
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'backend').mkdir()
            (root / 'backend/Dockerfile.phase7-observe').write_text('FROM scratch')
            (root / 'backend/phase7-entrypoint.sh').write_text('exec java')
            config = root / 'deploy/helm/virtual-room/files'
            config.mkdir(parents=True)
            jar, agent = root / 'app', root / 'agent'
            jar.write_bytes(b'jar')
            agent.write_bytes(b'reviewed fixture')
            (config / 'phase7-tools.lock.json').write_text(json.dumps({'java_agent': {'sha256': hashlib.sha256(agent.read_bytes()).hexdigest()}, 'backend_base_image': 'example.invalid/backend@sha256:' + 'a' * 64}))
            contexts = []
            def fail(args, **kwargs):
                contexts.append(Path(args[-1]))
                self.assertIn('--load', args)
                self.assertNotIn('--push', args)
                self.assertEqual((contexts[-1] / 'app.jar').read_bytes(), b'jar')
                raise subprocess.CalledProcessError(1, args, stderr=b'PRIVATE-SENTINEL')
            with patch.object(b, 'ROOT', root), patch.object(b.platform, 'system', return_value='Linux'), patch.object(b.platform, 'machine', return_value='x86_64'), patch.object(b.subprocess, 'run', side_effect=fail):
                with self.assertRaises(subprocess.CalledProcessError):
                    b.build(jar, agent, 'a' * 40)
            self.assertFalse(contexts[0].exists())

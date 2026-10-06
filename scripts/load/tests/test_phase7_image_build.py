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

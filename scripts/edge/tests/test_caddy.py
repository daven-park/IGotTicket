"""EDGE: preserve public output while generating explicit, validated Caddy inputs."""
import hashlib
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
UPSTREAMS = {'core': 'https://core.example.invalid:8443',
             'catalog': 'https://catalog.example.invalid:9443',
             'game': 'https://game.example.invalid:10443', 'frontend': 'frontend:8081'}


def common():
    return runpy.run_path(str(HERE.parent / 'caddy.py'))['render_caddy']


class CaddyTemplateTests(unittest.TestCase):
    def test_EDGE_01_explicit_inputs(self):
        render = common()
        text = render('edge.example.invalid', upstreams=UPSTREAMS, split_services=True)
        self.assertIn('\nedge.example.invalid {\n', text)
        for upstream in UPSTREAMS.values():
            self.assertEqual(text.count('reverse_proxy ' + upstream), 1)
        self.assertNotIn('ticketing-backend', text)
        self.assertNotIn('placeholder.invalid', text)

    def test_EDGE_01_tls_modes_and_literal_environment_reference(self):
        render = common()
        for mode in ('automatic', 'manual', 'tls-alpn'):
            with self.subTest(mode=mode):
                text = render('{$PUBLIC_HOST}', upstreams=UPSTREAMS, tls_mode=mode)
                self.assertIn('\n{$PUBLIC_HOST} {\n', text)
                self.assertEqual('tls /tls/public.crt /tls/public.key' in text, mode == 'manual')
                self.assertEqual('issuer acme' in text, mode == 'tls-alpn')
                self.assertEqual('disable_http_challenge' in text, mode == 'tls-alpn')
                self.assertEqual('auto_https disable_redirects' in text, mode == 'tls-alpn')
                self.assertIn('flush_interval -1', text)
                self.assertIn('X-Content-Type-Options nosniff', text)
                self.assertEqual(text.count('output discard'), 2)

    def test_EDGE_02_baseline_outputs(self):
        aws = runpy.run_path(str(ROOT / 'scripts/aws/demo/edge-config.py'))['configuration']
        gcp = runpy.run_path(str(ROOT / 'deploy/gcp-placement/render.py'))['bundle']
        cases = json.loads((HERE / 'fixtures/baseline.json').read_text())['cases']
        self.assertEqual(len(cases), 12)
        for case in cases:
            with self.subTest(kind=case['kind'], ref=case.get('ref'), role=case.get('role'),
                              split=case['split'], automatic_https=case.get('automatic_https')):
                if case['kind'] == 'aws':
                    value = aws('offline.example.invalid', 'caddy@sha256:' + 'a' * 64,
                                split_services=case['split'])
                else:
                    value = gcp(case['ref'], case['role'], case['split'],
                                automatic_https=case['automatic_https'])
                actual = hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                self.assertEqual(actual, case['canonical_sha256'])
                if 'caddyfile' in case:
                    self.assertEqual(value['caddyfile'], case['caddyfile'])

    def test_EDGE_03_exact_routes_and_private_precedence(self):
        render = common()
        legacy = render('edge.example.invalid', upstreams=UPSTREAMS)
        self.assertNotIn('@catalog', legacy)
        self.assertNotIn('@game', legacy)
        self.assertNotIn('/internal/practice', legacy)
        fenced = render('edge.example.invalid', upstreams=UPSTREAMS, block_private_bridge=True)
        self.assertIn('@private path /internal/practice /internal/practice/* /actuator', fenced)
        split = render('edge.example.invalid', upstreams=UPSTREAMS, split_services=True)
        self.assertIn('@catalog path /api/external-concerts\n', split)
        self.assertIn('@game path /api/practice/results /api/practice/records/me /api/practice/ranking\n', split)
        self.assertIn('/internal/practice /internal/practice/*', split)
        self.assertLess(split.index('@private path'), split.index('@catalog path'))
        self.assertLess(split.index('@catalog path'), split.index('@game path'))
        self.assertLess(split.index('@game path'), split.index('@api path'))
        self.assertNotIn('handle_path', split)
        self.assertNotIn('tls_insecure_skip_verify', split)

    def test_EDGE_03_rejected_site_injection(self):
        render = common()
        for site in ('localhost', '127.0.0.1', 'https://edge.example.invalid', '{$OTHER}',
                     'edge.example.invalid\nrespond bad', 'edge.example.invalid {', ''):
            with self.subTest(site=site):
                with self.assertRaises(ValueError):
                    render(site, upstreams=UPSTREAMS)

    def test_EDGE_03_rejected_upstreams(self):
        render = common()
        for invalid in (None, {}, {**UPSTREAMS, 'unexpected': 'other:80'}):
            with self.assertRaises(ValueError):
                render('edge.example.invalid', upstreams=invalid)
        for target in ('core:0', 'core:65536', 'core:80\nrespond bad', 'core:80 {',
                       'https://user:pass@core:80', 'https://core:80/path', 'ftp://core:80',
                       'core name:80', 'https://core:80#fragment', ''):
            with self.subTest(target=target):
                with self.assertRaises(ValueError):
                    render('edge.example.invalid', upstreams={**UPSTREAMS, 'core': target})

    def test_EDGE_03_rejected_modes(self):
        render = common()
        for mode in ('unknown', '', None, 'manual\nrespond bad'):
            with self.assertRaises(ValueError):
                render('edge.example.invalid', upstreams=UPSTREAMS, tls_mode=mode)

    def test_EDGE_04_check_requires_disposable_hosted_runner(self):
        guard = runpy.run_path(str(HERE.parent / 'check.py'))['validate_runner']
        allowed = {'GITHUB_ACTIONS': 'true', 'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64',
                   'PLACEMENT_DISPOSABLE_RUNNER': 'github-hosted'}
        guard(allowed)
        for key, value in [('GITHUB_ACTIONS', 'false'), ('RUNNER_OS', 'Windows'),
                           ('RUNNER_ARCH', 'ARM64'), ('PLACEMENT_DISPOSABLE_RUNNER', 'self-hosted')]:
            with self.assertRaises(ValueError):
                guard({**allowed, key: value})


if __name__ == '__main__':
    unittest.main()

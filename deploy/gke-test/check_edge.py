"""Hosted disposable runner only: syntax-check the actual GKE edge configuration."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from render import bundle, ROOT


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('PLACEMENT_DISPOSABLE_RUNNER') != 'github-hosted':
        raise SystemExit('disposable_hosted_runner_required')
    release = json.loads((ROOT / 'docs/evidence/gcp-test-release-20261205/manifest.json').read_text())
    release.update(cluster='vr-test-gke', namespace='vr-test-gke')
    release['secret_versions'].pop('catalog')
    release['secret_versions']['data-tls'] = '1'
    # The reviewed public source of the mirrored Caddy digest; no registry credentials needed.
    image = json.loads((ROOT / 'deploy/aws-demo/image.json').read_text())['caddy_image']
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'Caddyfile'
        configs = [bundle(release, host) for host in ['igott.duckdns.org', '34-47-64-232.sslip.io']]
        for config in configs:
            edge = next(x for x in config['items'] if x['kind'] == 'ConfigMap' and x['metadata']['name'] == 'edge-config')
            path.write_text(edge['data']['Caddyfile'])
            result = subprocess.run(['docker', 'run', '--rm', '--network=none', '-v',
                str(path) + ':/etc/caddy/Caddyfile:ro', image, 'caddy', 'validate',
                '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile'], capture_output=True, timeout=180)
            if result.returncode:
                raise SystemExit('gke_caddy_validation_failed_output_omitted')
    print(json.dumps({'gke_caddy_configs_validated': 2}))

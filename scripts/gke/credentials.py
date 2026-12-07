"""Native DNS-based exec authentication; never prints kubeconfig or native stderr."""
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
from cicd import PROJECT, ZONE, CLUSTER, controller_context


def validate_config(config):
    if config.get('current-context') != f'gke_{PROJECT}_{ZONE}_{CLUSTER}':
        raise ValueError('unexpected_kube_context')
    if len(config['clusters']) != 1 or len(config['users']) != 1:
        raise ValueError('one_cluster_user_required')
    endpoint = urlsplit(config['clusters'][0]['cluster']['server'])
    user = config['users'][0]['user']
    if (endpoint.scheme != 'https' or not endpoint.hostname.endswith('.gke.goog')
            or set(user) != {'exec'} or Path(user['exec']['command']).name != 'gke-gcloud-auth-plugin'):
        raise ValueError('dns_exec_authentication_required')


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=120)
    if result.returncode: raise RuntimeError('native_authentication_operation_failed')
    return result.stdout


if __name__ == '__main__':
    try:
        controller_context(os.environ)
        os.environ['KUBECONFIG'] = str(Path(os.environ['RUNNER_TEMP']) / 'gke-exec-kubeconfig')
        os.environ['USE_GKE_GCLOUD_AUTH_PLUGIN'] = 'True'
        command('gcloud', 'container', 'clusters', 'get-credentials', CLUSTER,
                '--zone=' + ZONE, '--project=' + PROJECT, '--dns-endpoint', '--quiet')
        validate_config(json.loads(command('kubectl', 'config', 'view', '--minify', '-o', 'json')))
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as output:
            output.write('KUBECONFIG=' + os.environ['KUBECONFIG'] + '\nUSE_GKE_GCLOUD_AUTH_PLUGIN=True\n')
        print(json.dumps({'gke_authentication': 'DNS_EXEC_CONFIGURED'}))
    except Exception:
        print(json.dumps({'gke_authentication': 'FAILED', 'details_omitted': True})); sys.exit(1)

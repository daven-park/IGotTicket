"""Select one successful current-head develop artifact before requesting any cloud credentials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from cicd import REPOSITORY, REPOSITORY_ID, BUILD_WORKFLOW, controller_context, read_artifact, validate_run


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https': raise ValueError('https_artifact_required')
        result = super().redirect_request(request, fp, code, message, headers, newurl)
        if urllib.parse.urlsplit(request.full_url).netloc != urllib.parse.urlsplit(newurl).netloc:
            result.remove_header('Authorization')
        return result


def get(path, *, binary=False):
    request = urllib.request.Request('https://api.github.com/repos/' + REPOSITORY + '/' + path,
        headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28'})
    with urllib.request.build_opener(SafeRedirect()).open(request, timeout=45) as response:
        raw = response.read(65537 if binary else 1024 * 1024)
    if binary:
        if len(raw) > 65536: raise ValueError('artifact_size_limit')
        return raw
    return json.loads(raw)


def select(event, output):
    workflow = get('actions/workflows/' + urllib.parse.quote(Path(BUILD_WORKFLOW).name))
    head = get('git/ref/heads/develop')['object']['sha']
    if event.get('workflow_run'):
        run = get('actions/runs/' + str(event['workflow_run']['id']))
        if run.get('head_sha') != head: return False
        if run.get('conclusion') != 'success': return False
    else:
        runs = get('actions/workflows/' + str(workflow['id']) + '/runs?branch=develop&event=push&status=success&per_page=20')
        run = next((r for r in runs['workflow_runs'] if r.get('head_sha') == head), None)
        if run is None: return False
    if (run.get('conclusion') != 'success' or run.get('event') != 'push'
            or run.get('head_branch') != 'develop' or str(run.get('head_repository', {}).get('id')) != REPOSITORY_ID
            or run.get('workflow_id') != workflow['id']):
        raise ValueError('untrusted_release_run')
    artifacts = get('actions/runs/' + str(run['id']) + '/artifacts')['artifacts']
    matches = [a for a in artifacts if a['name'] == 'gke-develop-release' and not a.get('expired')]
    if len(matches) != 1: raise ValueError('one_release_artifact_required')
    artifact = matches[0]
    if artifact.get('size_in_bytes', 0) > 65536: raise ValueError('artifact_size_limit')
    raw = get('actions/artifacts/' + str(artifact['id']) + '/zip', binary=True)
    digest = artifact.get('digest')
    if digest is not None and digest != 'sha256:' + hashlib.sha256(raw).hexdigest():
        raise ValueError('artifact_digest_mismatch')
    value = read_artifact(raw)
    validate_run(run, workflow, head, value)
    if get('git/ref/heads/develop')['object']['sha'] != head: return False
    output.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-now', action='store_true')
    args = parser.parse_args()
    try:
        controller_context(os.environ, verify_now=args.verify_now)
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
        ready = select(event, args.output)
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            out.write('release_ready=' + str(ready).lower() + '\n')
        print(json.dumps({'release_selection': 'READY' if ready else 'NO_CURRENT_SUCCESSFUL_BUILD'}))
    except Exception:
        print(json.dumps({'release_selection': 'FAILED', 'details_omitted': True})); sys.exit(1)

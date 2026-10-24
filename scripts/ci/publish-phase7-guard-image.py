#!/usr/bin/env python3
"""Manual CI publication candidate for the standalone preservation guard. No deploy path."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import tempfile
import time
import urllib.error
import uuid

ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
image=module('standalone_guard_builder','scripts/load/build-phase7-guard-image.py')
# Reuse the fixed GAR host/repository manifest protocol and safe diagnostics, not the app build/publish entrypoint.
registry=module('guard_registry_protocol','scripts/ci/publish-phase7-diagnostic-image.py')
REFS={'refs/heads/develop','refs/heads/daven-park/phase7-single-pod-capacity'}


def context(env,publishing=False):
    if (env.get('GITHUB_ACTIONS')!='true' or env.get('GITHUB_EVENT_NAME')!='workflow_dispatch'
            or env.get('GITHUB_REPOSITORY')!='daven-park/virtual_room_test' or env.get('GITHUB_REF') not in REFS
            or platform.system()!='Linux' or platform.machine()!='x86_64'):image.fail('context')
    for key,pattern in (('GITHUB_SHA','[0-9a-f]{40}'),('EXPECTED_REVISION','[0-9a-f]{40}'),('GITHUB_RUN_ID','[1-9][0-9]*'),('GITHUB_RUN_ATTEMPT','[1-9][0-9]*')):
        if not re.fullmatch(pattern,env.get(key,'')):image.fail('context')
    if env['EXPECTED_REVISION']!=env['GITHUB_SHA']:image.fail('revision')
    if publishing and (env.get('PHASE7_GUARD_APPROVED')!='true' or env.get('GCP_PROJECT_ID')!='virtual-room-504602'):image.fail('approval')
    revision=registry.command('revision',['git','-C',str(ROOT),'rev-parse','HEAD']).strip()
    if revision!=env['GITHUB_SHA']:image.fail('revision')
    profile,lock,checksum=image.candidate()
    proof=image.reviewed(ROOT/image.EVIDENCE)
    runtime=proof.get('runtime_probe',{})
    expected_codes=(None,'rollout_guard_expired','preservation_identity_changed','rollout_guard_changed','rollout_guard_changed','rollout_guard_source','rollout_guard_input')
    smokes=proof.get('smoke',[])
    if (proof.get('passed') is not True or proof.get('candidate_sha256')!=checksum
            or proof.get('source_sha256')!=profile['source_sha256'] or proof.get('inputs')!=lock
            or runtime.get('passed') is not True or runtime.get('uid')!=65532 or runtime.get('gid')!=65532
            or runtime.get('module_sha256')!={n:profile['source_sha256']['scripts/load/'+n] for n in image.MODULES}
            or runtime.get('kubectl_version')!=lock['kubectl_version'] or runtime.get('kubectl_binary_sha256')!=lock['kubectl_binary_sha256']
            or runtime.get('root_write_blocked') is not True or runtime.get('write_errno')!=30 or runtime.get('kubeconfig_empty') is not True
            or not re.fullmatch(r'3\.12\.[0-9]+',runtime.get('python_version',''))
            or proof.get('private_build_directory_removed') is not True
            or not image.native_verified(proof.get('native_client')) or proof.get('native_network_removed') is not True
            or not image.native_output_verified(proof.get('native_output'))
            or not image.native_network_verified(proof.get('native_network'))
            or proof.get('cleanup_failed') or proof.get('local_image_retained') is not False
            or [(v.get('case'),v.get('passed')) for v in smokes]!=[(n,True) for n in ('normal','stale','uid','growth','content','denied','missing')]
            or [v.get('code') for v in smokes]!=list(expected_codes)
            or [v.get('exit') for v in smokes]!=[0,2,2,2,2,2,2]):image.fail('vm_evidence')
    return profile,lock,checksum


def publish(work,env,report):
    profile,lock,checksum=context(env,publishing=True)
    prepared=image.reviewed(work/'preparation-summary.json')
    if (prepared.get('passed') is not True or prepared.get('source_revision')!=env['GITHUB_SHA']
            or prepared.get('candidate_sha256')!=checksum or prepared.get('source_sha256')!=profile['source_sha256']
            or prepared.get('inputs')!=lock or prepared.get('local_image_retained') is not True
            or not image.native_verified(prepared.get('native_client')) or prepared.get('native_network_removed') is not True
            or not image.native_output_verified(prepared.get('native_output'))
            or not image.native_network_verified(prepared.get('native_network'))
            or not re.fullmatch('phase7-guard-local:[0-9a-f]{16}',prepared.get('local_tag',''))
            or not re.fullmatch('sha256:[0-9a-f]{64}',prepared.get('local_image_id',''))):image.fail('preparation')
    name='phase7-preservation-guard-'+env['GITHUB_SHA'][:12]+'-ci-'+env['GITHUB_RUN_ID']+'-'+env['GITHUB_RUN_ATTEMPT']
    tag=registry.HOST+'/'+registry.REPO+':'+name
    report.update(candidate_sha256=checksum,source_revision=env['GITHUB_SHA'],tag=tag,local_image_id=prepared['local_image_id'])
    def checkpoint(stage):
        report['stage']=stage
        (work/'publication-summary.json').write_text(json.dumps(report,indent=2)+'\n')
    checkpoint('authenticate')
    token=registry.command('authenticate',['gcloud','auth','print-access-token']).strip()
    if not token or any(c.isspace() for c in token):image.fail('authentication')
    checkpoint('tag_preflight')
    try:registry.manifest(name,token)
    except urllib.error.HTTPError as error:
        report['tag_preflight_http_status']=error.code
        if error.code!=404:raise
    else:image.fail('tag_exists')
    directory=None
    try:
        with tempfile.TemporaryDirectory(prefix='phase7-guard-registry-') as directory:
            dockerenv=dict(os.environ,DOCKER_CONFIG=directory)
            checkpoint('login')
            registry.command('login',['docker','--config',directory,'login',registry.HOST,'--username','oauth2accesstoken','--password-stdin'],stdin=token+'\n')
            checkpoint('local_verify')
            if image.inspect(dockerenv,prepared['local_tag'])['Id']!=prepared['local_image_id']:image.fail('local_image_changed')
            image.verify_image(dockerenv,prepared['local_tag'],profile,lock,checksum,uuid.uuid4().hex[:16])
            if image.docker(dockerenv,'image','inspect',tag,check=False).returncode==0:image.fail('local_tag_exists')
            image.docker(dockerenv,'tag',prepared['local_tag'],tag)
            checkpoint('push');report['push_attempted']=True;checkpoint('push')
            image.docker(dockerenv,'push',tag,timeout=360);report['pushed']=True
            checkpoint('registry_manifest')
            digest,data=registry.manifest(name,token);again,repeated=registry.manifest(digest,token)
            if digest!=again or data!=repeated or data.get('config',{}).get('digest')!=prepared['local_image_id']:image.fail('registry_config')
            immutable=registry.HOST+'/'+registry.REPO+'@'+digest
            checkpoint('pull_verify');image.docker(dockerenv,'pull',immutable,timeout=180)
            if immutable not in image.inspect(dockerenv,immutable).get('RepoDigests',[]):image.fail('repo_digest')
            image.verify_image(dockerenv,immutable,profile,lock,checksum,uuid.uuid4().hex[:16])
            report.update(passed=True,stage='complete',registry_digest=digest,guard_image=tag+'@'+digest,
                          manifest_hash_verified=True,pulled_artifact_verified=True)
    finally:
        token=None
        report['temporary_registry_config_removed']=directory is None or not Path(directory).exists()


def cleanup(work):
    report=dict(passed=True,removed_owned_tags=0)
    files=[work/n for n in ('preparation-summary.json','publication-summary.json') if (work/n).exists()]
    for file in files:
        value=image.reviewed(file);tag=value.get('local_tag') if file.name.startswith('preparation') else value.get('tag')
        if not tag:continue
        if not (re.fullmatch('phase7-guard-local:[0-9a-f]{16}',tag) or re.fullmatch(re.escape(registry.HOST+'/'+registry.REPO)+r':phase7-preservation-guard-[0-9a-f]{12}-ci-[1-9][0-9]*-[1-9][0-9]*',tag)):image.fail('cleanup_reference')
        result=image.docker(None,'image','inspect',tag,check=False)
        if result.returncode==0:
            data=json.loads(result.stdout)[0]
            if data['Config'].get('Labels',{}).get('io.virtual-room.guard.candidate')!=value.get('candidate_sha256'):image.fail('cleanup_ownership')
            image.docker(None,'image','rm',tag);report['removed_owned_tags']+=1
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=('validate','prepare','publish','cleanup'));parser.add_argument('--work-dir',required=True,type=Path);args=parser.parse_args()
    args.work_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    report=dict(schema=1,passed=False,pushed=False,push_attempted=False,stage=args.mode,raw_output_stored=False);began=time.monotonic()
    try:
        env=dict(os.environ)
        if args.mode=='cleanup':report.update(cleanup(args.work_dir))
        elif args.mode=='publish':publish(args.work_dir,env,report)
        else:
            profile,lock,checksum=context(env,publishing=env.get('PHASE7_GUARD_APPROVED')=='true')
            if args.mode=='validate':report.update(passed=True,candidate_sha256=checksum)
            else:report.update(image.build(args.work_dir,keep=True),source_revision=env['GITHUB_SHA'])
    except Exception as error:
        report.update(passed=False,failure_code=str(error) if isinstance(error,ValueError) and re.fullmatch('guard_image_[a-z_]+',str(error)) else 'guard_image_'+args.mode+'_failed',diagnostic=registry.diagnostic(error))
    report['elapsed_seconds']=round(time.monotonic()-began,3)
    name={'validate':'context','prepare':'preparation','publish':'publication','cleanup':'cleanup'}[args.mode]+'-summary.json'
    (args.work_dir/name).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())

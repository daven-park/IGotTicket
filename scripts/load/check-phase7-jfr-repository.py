#!/usr/bin/env python3
"""VM-only physical retention probe; selected temporary chunks never leave owned workspace."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile


def chunk_configuration(stdout):
    # JDK21 prints "Max. chunk size:"; accept fixed labels/units, never a raw line.
    match=re.search(r'^\s*(?:maxchunksize\s*[:=]|Max\.?\s+chunk\s+size:)\s*'
        r'(\d+(?:\.\d+)?\s*(?:bytes|kB|MB|GB|B))\s*$',stdout,re.I|re.M)
    return match[1] if match else None


def probe(parent, mode, seconds=180, delay_ms=0, idle_seconds=65):
    if mode not in ('legacy', 'bounded'):
        raise ValueError('probe_mode')
    result=dict(mode=mode,passed=False,logical_max_age_seconds=60,logical_max_size_bytes=8*1024*1024,
                repository_limit_bytes=16*1024*1024,chunk_option='default' if mode=='legacy' else '1m',
                stack_trace=False,selected_event_types=3,raw_chunks_exported=False,rows=[])
    work=Path(tempfile.mkdtemp(prefix='jfr-owned-',dir=parent));os.chmod(work,0o700)
    try:
        source=Path(__file__).with_name('fixtures')/'Phase7JfrRepositoryProbe.java'
        result['fixture_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
        env={k:v for k,v in os.environ.items() if k not in ('JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','_JAVA_OPTIONS')}
        compile_result=subprocess.run(['javac','-d',str(work),str(source)],env=env,capture_output=True,timeout=30)
        result['compile_exit']=compile_result.returncode
        if compile_result.returncode:return result
        repo=work/'repository';repo.mkdir(mode=0o700)
        options='-XX:FlightRecorderOptions=repository='+str(repo)+(',maxchunksize=1m' if mode=='bounded' else '')
        child=subprocess.Popen(['java','-Xms32m','-Xmx32m','-Xmn1m','-XX:+UseSerialGC',options,'-cp',str(work),
            'Phase7JfrRepositoryProbe',str(repo),str(seconds),str(delay_ms),str(idle_seconds)],
            env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            # Read configuration of this owned probe JVM, never the active dev JVM.
            import time
            time.sleep(2)
            config=subprocess.run(['jcmd',str(child.pid),'JFR.configure'],env=env,capture_output=True,text=True,timeout=10)
            result['effective_max_chunk_size']=chunk_configuration(config.stdout)
            result['configuration_read_exit']=config.returncode
            stdout,stderr=child.communicate(timeout=seconds+30)
            p=subprocess.CompletedProcess(child.args,child.returncode,stdout,stderr)
        finally:
            if child.poll() is None:child.kill();child.communicate(timeout=10)
        result['exit']=p.returncode;result['discarded_stderr_bytes']=len(p.stderr)
        result['jdk_version']=subprocess.run(['java','-version'],env=env,capture_output=True,text=True,timeout=5).stderr.splitlines()[0].split('\"')[1]
        result['rows']=[json.loads(line) for line in p.stdout.splitlines() if line.startswith('{')]
        samples=[r for r in result['rows'] if 'repository_bytes' in r]
        result['max_repository_bytes']=max((r['repository_bytes'] for r in samples),default=0)
        result['stop_reason']=next((r['stop_reason'] for r in result['rows'] if 'stop_reason' in r),'duration_complete')
        result['distinct_chunks']=len({f['inode'] for r in samples for f in r['files']})
        result['removed_chunks']=len({f['inode'] for r in samples for f in r['files']}-{f['inode'] for f in samples[-1]['files']}) if samples else 0
        result['passed']=bool(p.returncode==0 and samples and result['rows'][-1].get('remaining_recordings')==0
            and result['max_repository_bytes']<=result['repository_limit_bytes'] and samples[-1]['loss_events']==0
            and all(r['stream_errors']==0 for r in samples)
            and all(0 <= r['epoch_ms']-r['flush_epoch_ms']<=5000 for r in samples if r['elapsed_seconds']>5))
    except Exception as error:
        result['exception_class']=type(error).__name__
    finally:
        shutil.rmtree(work);result['owned_workspace_removed']=not work.exists()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--parent',type=Path,required=True);p.add_argument('--mode',choices=('legacy','bounded'),required=True)
    p.add_argument('--seconds',type=int,default=180);p.add_argument('--delay-ms',type=int,default=0);p.add_argument('--idle-seconds',type=int,default=65)
    args=p.parse_args();print(json.dumps(probe(args.parent,args.mode,args.seconds,args.delay_ms,args.idle_seconds)))

"""Read-only, identity-fenced bounded snapshot/follow tap. Raw logs live only in memory."""
import collections
import importlib.util
import json
import re
import subprocess
import threading
import time
from pathlib import Path

spec=importlib.util.spec_from_file_location('numeric_source_reader',Path(__file__).with_name('collect-phase7-numeric.py'))
reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
MAX_RAW=256*1024
MAX_LINE=64*1024
MAX_PENDING=8192
NUMERIC=re.compile(rb'^.*\bPhase7NumericMonitor\s*:\s*phase7_numeric (\{.*\})$')


def row(raw):
    if len(raw)>MAX_LINE:raise reader.NumericFailure('numeric_size')
    match=NUMERIC.fullmatch(raw)
    if not match:return None
    try:return reader.read(match[1].decode('utf-8'))
    except UnicodeError:raise reader.NumericFailure('numeric_schema') from None


class PodLogSource:
    def __init__(self,context,namespace,pod,clock=time.monotonic,expected=None):
        if namespace!='virtual-room-dev' or not re.fullmatch('[a-z0-9][a-z0-9.-]*',pod):raise reader.NumericFailure('numeric_source')
        self.prefix=['kubectl','--context',context,'--request-timeout=3s','-n',namespace]
        self.pod=pod;self.clock=clock;self.pending=collections.deque();self.lock=threading.Lock()
        self.process=None;self.threads=[];self.failure=None;self.identity=None;self.closed=False
        self.expected=expected
        self.snapshot_seen={};self.last_sequence=0;self.last_receipt=None;self.stderr_bytes=0

    def command(self,args):
        try:return subprocess.run(self.prefix+args,capture_output=True,check=True,timeout=3).stdout
        except Exception:raise reader.NumericFailure('numeric_source') from None

    def fence(self):
        raw=self.command(['get','pod',self.pod,'-o','json'])
        if len(raw)>MAX_RAW:raise reader.NumericFailure('numeric_batch')
        try:
            data=json.loads(raw);meta=data['metadata'];statuses=[s for s in data['status']['containerStatuses'] if s['name']=='backend']
            if meta.get('deletionTimestamp') or len(statuses)!=1:raise ValueError()
            status=statuses[0];started=status['state']['running']['startedAt']
            if not status['ready'] or status['restartCount']!=0 or not re.fullmatch('[0-9a-f-]{36}',meta['uid']):raise ValueError()
            identity=(meta['uid'],status['containerID'],status['imageID'],started,status['restartCount'])
        except (ValueError,KeyError,TypeError):raise reader.NumericFailure('numeric_source') from None
        if self.expected and (identity[0]!=self.expected['pod_uid'] or identity[2]!=self.expected['image_id']):
            raise reader.NumericFailure('numeric_identity_changed')
        if self.identity is None:self.identity=identity
        if self.identity!=identity:raise reader.NumericFailure('numeric_identity_changed')
        return started

    def append(self,value):
        with self.lock:
            if len(self.pending)>=MAX_PENDING:self.failure='numeric_reader_overflow'
            else:
                self.pending.append(value)
                self.last_receipt=self.clock()

    def drain_stdout(self):
        tail=b'';window=self.clock();amount=0
        try:
            while not self.closed:
                chunk=self.process.stdout.read1(4096)
                if not chunk:
                    if not self.closed:self.failure='numeric_eof'
                    return
                now=self.clock()
                if now-window>=1:window=now;amount=0
                amount+=len(chunk)
                if amount>4*1024*1024:self.failure='numeric_raw_limit';return
                tail+=chunk
                while b'\n' in tail:
                    raw,tail=tail.split(b'\n',1);value=row(raw)
                    if value is not None:self.append(value)
                if len(tail)>MAX_LINE:self.failure='numeric_size';return
        except Exception as error:
            self.failure=error.code if isinstance(error,reader.NumericFailure) else 'numeric_source'

    def drain_stderr(self):
        try:
            while True:
                data=self.process.stderr.read(4096)
                if not data:return
                self.stderr_bytes+=len(data)
                if self.stderr_bytes>32*1024:self.failure='numeric_source';return
        except Exception:
            if not self.closed:self.failure='numeric_source'

    def follow_command(self, since):
        return self.prefix+['logs',self.pod,'-c','backend','--follow','--since-time='+since]

    def initialize(self):
        began=self.clock();self.fence()
        # Follow before snapshot. Starting at now is explicit: no claim about earlier log coverage.
        import datetime
        since=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        try:
            self.process=subprocess.Popen(self.follow_command(since),
                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            for target in (self.drain_stdout,self.drain_stderr):
                thread=threading.Thread(target=target,daemon=True);thread.start();self.threads.append(thread)
            while True:
                raw=self.command(['logs',self.pod,'-c','backend','--since-time='+since,'--limit-bytes='+str(MAX_RAW+1)])
                if len(raw)>MAX_RAW:raise reader.NumericFailure('numeric_batch')
                values=[value for rawline in raw.splitlines() if (value:=row(rawline)) is not None]
                heartbeats=[v for v in values if v['kind']=='heartbeat']
                if heartbeats:break
                if self.failure:raise reader.NumericFailure(self.failure)
                if self.clock()-began>=3:raise reader.NumericFailure('numeric_not_ready')
                time.sleep(.05)
            baseline=heartbeats[-1]
            self.snapshot_seen={v['seq']:v for v in values}
            if len(self.snapshot_seen)!=len(values):raise reader.NumericFailure('numeric_duplicate_conflict')
            self.last_sequence=baseline['seq'];self.last_receipt=self.clock()
            self.fence()
            if self.clock()-began>4:raise reader.NumericFailure('numeric_collection_budget')
            return json.dumps(baseline)
        except Exception:
            self.close();raise

    def poll(self):
        self.fence()
        if self.failure:raise reader.NumericFailure(self.failure)
        if self.last_receipt is None or self.clock()-self.last_receipt>5:raise reader.NumericFailure('numeric_not_ready')
        with self.lock:pending=list(self.pending);self.pending.clear()
        result=[];size=0
        for value in pending:
            seq=value['seq']
            if seq<=self.last_sequence:
                known=self.snapshot_seen.get(seq)
                if known is not None and known!=value:raise reader.NumericFailure('numeric_duplicate_conflict')
                if seq>min(self.snapshot_seen,default=seq) and known is None:raise reader.NumericFailure('numeric_sequence_gap')
                continue
            if seq!=self.last_sequence+1:raise reader.NumericFailure('numeric_sequence_gap')
            text=json.dumps(value);size+=len(text.encode())
            if len(result)==512 or size>64*1024:raise reader.NumericFailure('numeric_batch')
            result.append(text);self.last_sequence=seq;self.last_receipt=self.clock();self.snapshot_seen[seq]=value
            if len(self.snapshot_seen)>8192:del self.snapshot_seen[min(self.snapshot_seen)]
        self.fence()
        return result

    def server_upper_epoch_ms(self):
        began=self.clock();raw=self.command(['exec',self.pod,'-c','backend','--','/bin/date','+%s'])
        if not re.fullmatch(rb'[0-9]{10}\n',raw):raise reader.NumericFailure('numeric_clock_unknown')
        # Seconds precision and full round-trip are conservative freshness uncertainty, not overlap accuracy.
        return int(raw)*1000+1000+int((self.clock()-began)*1000)

    def close(self):
        self.closed=True
        if self.process:
            if self.process.poll() is None:
                try:self.process.terminate()
                except ProcessLookupError:pass
                try:self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=3)
            for thread in self.threads:thread.join(timeout=3)
            for stream in (self.process.stdout,self.process.stderr):stream.close()

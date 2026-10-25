"""Numeric sampler: fixed errors, current-JVM baseline and conservative request correlation."""
import importlib.util
from pathlib import Path
import re
import threading
import traceback
import time


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result

reader = module('numeric_reader', 'collect-phase7-numeric.py')
source_module = module('numeric_source', 'phase7-numeric-source.py')
# One exception class across the tap and adapter keeps fixed source errors intact.
reader = source_module.reader


class NumericObserver:
    def __init__(self, fetch, sink, abort, source=None):
        self.fetch, self.abort, self.source = fetch, abort, source
        self.sink = lambda record: sink(dict(epoch_seconds=time.time(), **record))
        self.evidence = reader.NumericEvidence(lambda row: self.sink(dict(event='numeric_event_evidence', sample=row)))
        self.failure = None
        self.requests = {}
        self.lock = threading.Lock()
        self.closed = False
        self.sample_lock = threading.Lock()
        self.finished = threading.Event()
        self.thread = None

    @classmethod
    def connect(cls, context, namespace, pod, sink, abort=lambda code: None, expected=None):
        source = source_module.PodLogSource(context, namespace, pod, expected=expected)
        obj = cls(source.poll, sink, abort, source)
        try:
            baseline = obj.evidence.bootstrap(source.initialize())
            obj.sink(dict(event='numeric_baseline', **baseline))
            deadline = time.monotonic()+5
            while True:
                obj.evidence.feed(source.poll())
                if obj.evidence.clock_error_ms is not None:
                    obj.evidence.ready(source.server_upper_epoch_ms())
                    return obj
                if time.monotonic()>=deadline: raise reader.NumericFailure('numeric_not_ready')
                time.sleep(.05)
        except Exception as error:
            obj.failed(error)
            obj.close()
            raise reader.NumericFailure(obj.failure) from None

    def failed(self, error, stopped=False):
        self.failure = self.failure or (error.code if isinstance(error, reader.NumericFailure) else 'numeric_collection_failed')
        if not stopped:self.abort('observation_failed')
        locations=[dict(file=Path(frame.filename).name, function=frame.name, line=frame.lineno)
            for frame in traceback.extract_tb(error.__traceback__)
            if Path(frame.filename).name in ('phase7-numeric-source.py','collect-phase7-numeric.py','phase7-numeric-observer.py')
            and re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',frame.name)]
        kind=type(error).__name__
        if kind not in ('NumericFailure','OSError','TimeoutExpired','CalledProcessError','ValueError','TypeError','KeyError'):kind='Other'
        source_diagnostics={}
        if isinstance(self.source,source_module.PodLogSource):
            self.source.fail(self.failure,'sample')
            source_diagnostics=self.source.diagnostics()
        producer_failure=getattr(error,'producer_failure',None)
        if producer_failure is None:producer_failure=source_diagnostics.get('producer_failure')
        readiness=reader.safe_readiness_diagnostic(getattr(error,'readiness_diagnostic',None))
        clock_probe={key:value for key,value in (reader.safe_readiness_diagnostic(getattr(self.source,'last_clock_diagnostic',None)) or {}).items()
            if key in ('raw_date_seconds','roundtrip_ms','clock_derived_upper_epoch_ms')}
        if readiness and clock_probe and clock_probe.get('clock_derived_upper_epoch_ms')==readiness.get('server_upper_epoch_ms'):
            readiness=reader.safe_readiness_diagnostic({**readiness,**clock_probe})
        try: self.sink(dict(event='numeric_observation_failed', code=self.failure, component='numeric_observer',
            readiness_diagnostic=readiness,
            exception_class=kind, failure_locations=locations,source_diagnostics=source_diagnostics,
            producer_failure=producer_failure,pending_validation_failure=getattr(error,'prefix_failure',None),last_preserved_sequence=self.evidence.preserved_sequence,
            sequence_gap_before_failure=(max(0,producer_failure['seq']-self.evidence.preserved_sequence-1) if producer_failure else None)))
        except Exception: self.abort('diagnostic_logging_failed')

    def note(self, record):
        if record.get('event') != 'request_server_evidence': return
        if not record.get('failure') and record.get('status', 0)<400 and record.get('completion')!='THREW': return
        nonce=record.get('request_id')
        if not isinstance(nonce,str) or not re.fullmatch('[0-9a-f]{32}',nonce): return
        with self.lock:
            if len(self.requests)>=8192: raise reader.NumericFailure('numeric_reader_overflow')
            self.requests[nonce]={key:record.get(key) for key in ('start_epoch_ms','elapsed_us')}

    def correlate(self, server_epoch_ms, final=False):
        with self.lock:
            pending=dict(self.requests)
        for nonce, request in pending.items():
            start=request['start_epoch_ms'];elapsed=request['elapsed_us']
            result=dict(observed_gc_pause_overlap_ns=None, coverage='UNKNOWN', exclusive_cause='UNKNOWN')
            complete=type(start) is int and type(elapsed) is int and start>0 and elapsed>=0
            end_ns=start*1000000+elapsed*1000 if complete else None
            if complete and end_ns>self.evidence.last_observed*1000000 and not final: continue
            if complete and not self.failure:
                try:result=self.evidence.overlap(start*1000000,end_ns,server_epoch_ms)
                except reader.NumericFailure:
                    if not final:raise
            self.sink(dict(event='numeric_failure_correlation',request_id=nonce,**result))
            with self.lock:self.requests.pop(nonce,None)

    def start(self, abort):
        self.abort=abort
        if self.failure:abort('observation_failed');return
        def run():
            while not self.finished.wait(1):
                if not self.sample():return
        self.thread=threading.Thread(target=run,daemon=True);self.thread.start()

    def sample(self, server_epoch_ms=None, clock_error_ms=None, final=False):
        with self.sample_lock:
            return self._sample(server_epoch_ms,clock_error_ms,final)

    def _sample(self, server_epoch_ms=None, clock_error_ms=None, final=False):
        if self.failure:
            if final:self.correlate(self.evidence.last_observed, final=True)
            return False
        began = time.monotonic()
        try:
            self.evidence.feed(self.fetch())
            if server_epoch_ms is None: server_epoch_ms=self.source.server_upper_epoch_ms()
            self.evidence.ready(server_epoch_ms, clock_error_ms)
            if time.monotonic() - began > 4: raise reader.NumericFailure('numeric_collection_budget')
            self.correlate(server_epoch_ms, final)
            self.sink(dict(event='numeric_observation_sample', sequence=self.evidence.sequence,
                records=len(self.evidence.rows), collection_seconds=time.monotonic()-began,
                source_clock_consistency_ms=self.evidence.clock_error_ms, exclusive_cause='UNKNOWN'))
            return True
        except Exception as error:
            # Stop promptly, then retain only the validated pre-failure prefix.
            self.abort('observation_failed')
            prefix_failure=None
            try:self.evidence.feed(getattr(error,'pending_lines',()))
            except reader.NumericFailure as prefix_error:prefix_failure=prefix_error.code
            if prefix_failure:
                try:self.sink(dict(event='numeric_pending_prefix_failed',code=prefix_failure,
                    last_preserved_sequence=self.evidence.preserved_sequence))
                except Exception:self.abort('diagnostic_logging_failed')
            self.failed(error,stopped=True)
            return False

    def close(self):
        if self.closed:return
        self.closed=True
        self.finished.set()
        if self.thread:
            self.thread.join(timeout=5)
            if self.thread.is_alive():
                if self.source:self.source.close()
                self.thread.join(timeout=5)
                if self.thread.is_alive():raise reader.NumericFailure("numeric_collection_budget")
        try:
            if self.requests:self.correlate(self.evidence.last_observed, final=True)
        finally:
            if self.source:self.source.close()


def prepare(context, namespace, pod, sink, expected=None):
    observer=NumericObserver.connect(context,namespace,pod,sink,expected=expected)
    try:
        if not observer.sample():raise reader.NumericFailure(observer.failure)
    finally:observer.close()

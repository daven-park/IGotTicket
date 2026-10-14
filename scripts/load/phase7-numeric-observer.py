"""Candidate numeric sampler adapter. Fetch must already fence source identity and bound raw log bytes.

No default GKE/log endpoint or enabled live runner flag until profile/repository review.
"""
import importlib.util
from pathlib import Path
import time

spec = importlib.util.spec_from_file_location('numeric_reader', Path(__file__).with_name('collect-phase7-numeric.py'))
reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)


class NumericObserver:
    def __init__(self, fetch, sink, abort):
        self.fetch, self.sink, self.abort = fetch, sink, abort
        self.evidence = reader.NumericEvidence(lambda row: self.sink(dict(event='numeric_event_evidence', sample=row)))
        self.failure = None

    def sample(self, server_epoch_ms, clock_error_ms):
        if self.failure: return False
        began = time.monotonic()
        try:
            lines = self.fetch()
            self.evidence.feed(lines)
            self.evidence.ready(server_epoch_ms, clock_error_ms)
            if time.monotonic() - began > 4: raise reader.NumericFailure('numeric_collection_budget')
            self.sink(dict(event='numeric_observation_sample', sequence=self.evidence.sequence,
                records=len(self.evidence.rows), collection_seconds=time.monotonic()-began,
                exclusive_cause='UNKNOWN'))
            return True
        except Exception as error:
            self.failure = error.code if isinstance(error, reader.NumericFailure) else 'numeric_collection_failed'
            self.abort('observation_failed')
            try: self.sink(dict(event='numeric_observation_failed', code=self.failure, component='numeric_observer'))
            except Exception: self.abort('diagnostic_logging_failed')
            return False

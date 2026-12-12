export interface ServerTimeSample {
  t0: number;
  serverMs: number;
  t1: number;
}

export function computeOffset(samples: ServerTimeSample[]): number | null {
  if (samples.length === 0) return null;

  const { t0, serverMs, t1 } = samples.reduce((best, sample) =>
    sample.t1 - sample.t0 < best.t1 - best.t0 ? sample : best,
  );
  return serverMs - (t0 + t1) / 2;
}

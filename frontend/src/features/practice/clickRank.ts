export const N = 10_000;
export const W = 120;
export const TAU = 10;

interface DistributionOptions {
  N?: number;
  W?: number;
  TAU?: number;
}

interface RankOptions {
  fasterReal?: number;
  realCount?: number;
}

function virtualCount(realCount: number, targetCount: number): number {
  return realCount < targetCount ? targetCount - realCount : 0;
}

function clickFraction(timeSeconds: number, windowSeconds: number, tau: number): number {
  return (1 - Math.exp(-timeSeconds / tau)) / (1 - Math.exp(-windowSeconds / tau));
}

export function clickDistribution() {
  return Array.from({ length: 20 }, (_, start) => ({
    start,
    fraction: clickFraction(start + 1, W, TAU) - clickFraction(start, W, TAU),
  }));
}

export function fasterVirtual(
  ms: number,
  realCount = 1,
  { N: targetCount = N, W: windowSeconds = W, TAU: tau = TAU }: DistributionOptions = {},
): number {
  const virtual = virtualCount(realCount, targetCount);
  const timeSeconds = ms / 1000;
  if (timeSeconds > windowSeconds) return virtual;

  const fraction = clickFraction(timeSeconds, windowSeconds, tau);
  const faster = Math.ceil(virtual * fraction) - 1;
  // Within the window the fraction is at most 1, so only the lower bound can be crossed.
  return faster < 0 ? 0 : faster;
}

export function clickRank(ms: number, { fasterReal = 0, realCount = 1 }: RankOptions = {}) {
  const virtual = virtualCount(realCount, N);
  const rank = fasterReal + fasterVirtual(ms, realCount) + 1;
  const total = realCount + virtual;
  const topPercent = Math.ceil(rank / total * 100);
  return { rank, total, topPercent, real: realCount, virtual };
}

export function formatSeconds(ms: number): string {
  return `${(ms / 1000).toFixed(3)}초`;
}

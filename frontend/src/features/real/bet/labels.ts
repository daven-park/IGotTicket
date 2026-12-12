import type { RealBetTarget } from '../../../types/real';

export const betTargets = {
  SEAT: { label: '좌석 확보', multiplier: 1.5 },
  TOP30: { label: '상위 30% 이내 좌석 확보', multiplier: 2 },
  TOP10: { label: '상위 10% 이내 좌석 확보', multiplier: 3 },
} satisfies Record<RealBetTarget, { label: string; multiplier: number }>;

export function betTargetLabel(target: RealBetTarget) {
  const { label, multiplier } = betTargets[target];
  return `${label} ×${multiplier}`;
}

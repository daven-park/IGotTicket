import { expect, it } from 'vitest';
import { sections, available } from './competition';

it('uses venue tiers and separates floor, stand and premium inventory', () => {
  expect(sections('KSPO DOME')).toContain('2층');
  expect(sections('고척스카이돔')).toContain('4층');
  expect(sections('네이버 아레나 앳 인스파이어')).toContain('300');
  expect(available('VIP', 1, 0)).toContain(1);
  expect(available('VIP', 1, 0)).not.toContain(2);
  expect(available('VIP', 1, 4)).not.toContain(1);
  expect(available('VIP', 10000, 0).length).toBeLessThan(available('A', 10000, 0).length);
  expect(available('A', 10000, 0).length).toBeLessThan(available('A', 1, 0).length);
  expect(available('A', 10000, 500)).toContain(24);
});

it('QC-06 clamps elapsed time before the first inventory update', () => {
  expect(available('VIP', 1, -0.1)).toEqual(available('VIP', 1, 0));
  expect(available('A', 5000, -8)).toEqual(available('A', 5000, 0));
});

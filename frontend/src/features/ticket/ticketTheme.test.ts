import { beforeAll, describe, expect, it } from 'vitest';
import { gradeColor } from '../real/booking/SeatMaps';

// Vitest는 CSS import를 빈 문자열로 바꾸므로 선언 원문을 파일에서 직접 읽는다.
let ticketCss = '';
beforeAll(async () => {
  const fs: { readFileSync(path: string, encoding: 'utf8'): string } = await import(/* @vite-ignore */ `node:${'fs'}`);
  ticketCss = fs.readFileSync('src/features/ticket/ticket.css', 'utf8');
});

const realTheme = '[data-real-theme], [data-real-theme] [data-ticket]';

function ruleBody(selector: string) {
  const start = ticketCss.indexOf(`${selector} {`);
  expect(start, `${selector} rule`).toBeGreaterThanOrEqual(0);
  return ticketCss.slice(start, ticketCss.indexOf('}', start));
}

describe('UIR-REAL-14', () => {
  it('UIR-REAL-14 overrides every flow palette inside real screens', () => {
    const palette = ruleBody(realTheme);
    expect(palette).toContain('--ticket: #c8361f;');
    expect(palette).toContain('--wash: #fff1ee;');
    expect(palette).toContain('--ticket-ink: #2a1838;');
    expect(palette).toContain('--ticket-line: #f5c2b8;');
    expect(palette).toContain('--ticket-weekend: #7a3fd6;');
    expect(palette).toContain('--ticket-highlight: #ffc46b;');

    const themeAt = ticketCss.indexOf(realTheme);
    for (const flowRule of ['[data-ticket="melon"] {', '[data-ticket="link"] {', '.ticket-wait[data-ticket="yes24"] {']) {
      expect(ticketCss.indexOf(flowRule), flowRule).toBeGreaterThanOrEqual(0);
      expect(ticketCss.indexOf(flowRule), flowRule).toBeLessThan(themeAt);
    }
    expect(ruleBody('[data-real-theme] .ticket-track')).toContain('background: #f1dcd6;');
    const stripe = ruleBody('[data-real-theme] .ticket-wait[data-ticket="melon"] .ticket-track i');
    expect(stripe).toContain('repeating-linear-gradient(115deg,var(--ticket) 0 12px,var(--ticket-line) 12px 24px)');
    expect(ticketCss).toContain('animation: ticket-stripe 1.2s linear infinite;');
    expect(ruleBody('[data-real-theme] .ticket-result')).toContain('background: var(--ticket-ink);');
    expect(ruleBody('[data-real-theme] .ticket-mast .ticket-timer')).toContain('color: var(--ticket-highlight);');
    expect(ruleBody('[data-real-theme][data-ticket="melon"] .ticket-mast .ticket-timer')).toContain('color: var(--ticket);');
  });

  it('UIR-REAL-14 uses the real palette for seat grades', () => {
    expect(gradeColor.VIP).toBe('bg-[#7a3fd6]');
    expect(gradeColor.R).toBe('bg-[#c8361f]');
    expect(gradeColor.S).toBe('bg-[#a85d0c]');
  });
});

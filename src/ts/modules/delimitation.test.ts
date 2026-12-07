// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import raw from '@/data/delimitation.json';
import { changeBin, extremes, formatSeats, initFreezeMap, initSeatsMap, perSeat, ratioBin, seatBin, type DelimData } from './delimitation';

const data = raw as DelimData;
const unit = (id: string) => data.freeze.units.find((u) => u.id === id)!;

describe('delimitation helpers', () => {
  it('puts every big state near the average in 1971 and spreads them by 2011', () => {
    const big = data.freeze.units.filter((u) => u.seats >= 10);
    const r71 = big.map((u) => perSeat(u, '1971', data.freeze.total['1971']).ratio);
    const r11 = big.map((u) => perSeat(u, '2011', data.freeze.total['2011']).ratio);
    expect(Math.min(...r71)).toBeGreaterThan(0.95);
    expect(Math.max(...r71)).toBeLessThan(1.07);
    expect(Math.min(...r11)).toBeLessThan(0.8);
    expect(Math.max(...r11)).toBeGreaterThan(1.2);
  });

  it('names Rajasthan and Kerala as the 2011 extremes among big states', () => {
    const { most, fewest } = extremes(data, '2011');
    expect(most.id).toBe('RJ');
    expect(fewest.id).toBe('KL');
  });

  it('bins ratios, seats and changes at their edges', () => {
    expect([0.84, 0.85, 0.93, 1.07, 1.08, 1.16].map(ratioBin)).toEqual([-2, -1, 0, 0, 1, 2]);
    expect([1, 2, 3, 10, 11, 40, 41, 80].map(seatBin)).toEqual([0, 0, 1, 1, 2, 3, 4, 4]);
    expect([-7, -4, -3, 0, 1, 4, 9].map(changeBin)).toEqual([-2, -2, -1, 0, 1, 2, 2]);
    expect(perSeat(unit('KL'), '2011', data.freeze.total['2011']).people).toBe(33406000 / 20);
  });

  it('shows odd seat counts after the rise as a range', () => {
    expect(formatSeats(120)).toBe('120');
    expect(formatSeats(37.5)).toBe('37–38');
  });
});

describe('delimitation maps', () => {
  const svg = (kind: string) => `<svg data-map="${kind}"><path data-st="KL"></path><path data-st="AP"></path><circle class="dm-dot" data-st="DL"></circle></svg>`;

  it('colours the freeze map for 2011 and moves with the year buttons', () => {
    document.body.innerHTML = `${svg('freeze')}<button data-year="1971"></button><button data-year="2011"></button><p data-freeze-info></p><span data-freeze-most></span>`;
    initFreezeMap(document, data);
    const kl = document.querySelector('[data-st="KL"]')!;
    expect(kl.getAttribute('class')).toBe('rm2');
    expect(document.querySelector('[data-st="DL"]')!.getAttribute('class')).toMatch(/^dm-dot r/);
    expect(document.querySelector('[data-freeze-most]')!.textContent).toContain('Rajasthan');
    (document.querySelector('[data-year="1971"]') as HTMLButtonElement).click();
    expect(kl.getAttribute('class')).toBe('rp0');
    expect(document.querySelector('[data-year="1971"]')!.getAttribute('aria-pressed')).toBe('true');
    kl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(document.querySelector('[data-freeze-info]')!.textContent).toContain('Kerala, 1971');
  });

  it('switches the seats map between today and the population redraw', () => {
    document.body.innerHTML = `${svg('seats')}<button data-view="now"></button><button data-view="byPop"></button><p data-seats-caption></p><div data-legend="seats"></div><div data-legend="change"></div><p data-seats-info></p>`;
    initSeatsMap(document, data);
    const kl = document.querySelector('[data-st="KL"]')!;
    expect(kl.getAttribute('class')).toBe('sp2');
    (document.querySelector('[data-view="byPop"]') as HTMLButtonElement).click();
    expect(kl.getAttribute('class')).toBe('cm2');
    expect((document.querySelector('[data-legend="seats"]') as HTMLElement).hidden).toBe(true);
    kl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(document.querySelector('[data-seats-info]')!.textContent).toContain('Kerala: 20 today, 30 after');
  });
});

// Delimitation page: colours the two India maps and fills their info panels.
// The SVG paths carry data-st (a State/UT id); everything else comes from the JSON.

export interface Unit {
  id: string;
  name: string;
  region: string;
  now: number;
  after: number;
  byPop: number;
  pop2011: number;
}
export interface FreezeUnit {
  id: string;
  name: string;
  members: string[];
  region: string;
  seats: number;
  pop: Record<string, number>;
}
export interface DelimData {
  units: Unit[];
  freeze: { years: string[]; total: Record<string, number>; units: FreezeUnit[] };
}

export type SeatView = 'now' | 'after' | 'byPop';

const SEATS_TOTAL = 543;

/** People per seat in a census year, and that figure as a ratio of the national average. */
export function perSeat(
  unit: FreezeUnit,
  year: string,
  total: number
): { people: number; ratio: number } {
  const people = unit.pop[year] / unit.seats;
  return { people, ratio: people / (total / SEATS_TOTAL) };
}

/** Five diverging bins around the national average: -2 (15%+ fewer people per MP) to +2 (15%+ more). Within 7% counts as even. */
export function ratioBin(ratio: number): number {
  if (ratio < 0.85) return -2;
  if (ratio < 0.93) return -1;
  if (ratio <= 1.07) return 0;
  if (ratio <= 1.15) return 1;
  return 2;
}

/** Sequential bins for seat counts today (1 seat up to 80). */
export function seatBin(seats: number): number {
  if (seats <= 2) return 0;
  if (seats <= 10) return 1;
  if (seats <= 20) return 2;
  if (seats <= 40) return 3;
  return 4;
}

/** Diverging bins for the change if seats followed the 2011 population. */
export function changeBin(change: number): number {
  if (change <= -4) return -2;
  if (change < 0) return -1;
  if (change === 0) return 0;
  if (change < 4) return 1;
  return 2;
}

/** 1.5 × 25 = 37.5: the bill sets no rounding rule, so show the two possible whole numbers. */
export function formatSeats(value: number): string {
  return Number.isInteger(value) ? String(value) : `${Math.floor(value)}–${Math.ceil(value)}`;
}

export function lakh(people: number): string {
  return `${(people / 100000).toFixed(1)} lakh`;
}

/** Largest states only (10+ seats), so a one-seat UT doesn't top the list. */
export function extremes(data: DelimData, year: string): { most: FreezeUnit; fewest: FreezeUnit } {
  const total = data.freeze.total[year];
  const big = data.freeze.units.filter((unit) => unit.seats >= 10);
  const sorted = [...big].sort(
    (a, b) => perSeat(b, year, total).people - perSeat(a, year, total).people
  );
  return { most: sorted[0], fewest: sorted[sorted.length - 1] };
}

function memberMap(data: DelimData): Map<string, FreezeUnit> {
  const map = new Map<string, FreezeUnit>();
  data.freeze.units.forEach((unit) => unit.members.forEach((id) => map.set(id, unit)));
  return map;
}

function shapes(svg: Element): Element[] {
  return Array.from(svg.querySelectorAll('[data-st]'));
}

function setBin(el: Element, prefix: string, bin: number): void {
  el.setAttribute(
    'class',
    `${el.classList.contains('dm-dot') ? 'dm-dot ' : ''}${prefix}${bin < 0 ? 'm' : 'p'}${Math.abs(bin)}`
  );
}

function bindPanel(
  svg: Element,
  panel: HTMLElement | null,
  describe: (id: string) => string
): void {
  if (!panel) return;
  const show = (target: EventTarget | null): void => {
    const el = (target as Element | null)?.closest?.('[data-st]');
    if (!el) return;
    shapes(svg).forEach((shape) =>
      shape.classList.toggle(
        'is-active',
        shape.getAttribute('data-st') === el.getAttribute('data-st')
      )
    );
    panel.textContent = describe(el.getAttribute('data-st') ?? '');
  };
  svg.addEventListener('pointerover', (event) => show(event.target));
  svg.addEventListener('click', (event) => show(event.target));
}

export function initFreezeMap(root: ParentNode, data: DelimData): void {
  const svg = root.querySelector('[data-map="freeze"]');
  if (!svg) return;
  const byMember = memberMap(data);
  const yearLabel = root.querySelector<HTMLElement>('[data-freeze-year]');
  const mostEl = root.querySelector<HTMLElement>('[data-freeze-most]');
  const fewestEl = root.querySelector<HTMLElement>('[data-freeze-fewest]');
  const avgEl = root.querySelector<HTMLElement>('[data-freeze-avg]');
  const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-year]'));
  const play = root.querySelector<HTMLButtonElement>('[data-freeze-play]');
  let year = data.freeze.years[data.freeze.years.length - 1];
  let timer: number | undefined;

  const render = (next: string): void => {
    year = next;
    const total = data.freeze.total[year];
    shapes(svg).forEach((el) => {
      const unit = byMember.get(el.getAttribute('data-st') ?? '');
      if (unit) setBin(el, 'r', ratioBin(perSeat(unit, year, total).ratio));
    });
    buttons.forEach((button) =>
      button.setAttribute('aria-pressed', String(button.dataset.year === year))
    );
    const { most, fewest } = extremes(data, year);
    if (yearLabel) yearLabel.textContent = year;
    if (avgEl) avgEl.textContent = lakh(total / SEATS_TOTAL);
    if (mostEl) mostEl.textContent = `${most.name}, ${lakh(perSeat(most, year, total).people)}`;
    if (fewestEl)
      fewestEl.textContent = `${fewest.name}, ${lakh(perSeat(fewest, year, total).people)}`;
  };

  const stop = (): void => {
    window.clearInterval(timer);
    timer = undefined;
    if (play) {
      play.textContent = 'Play 1971 → 2011';
      play.setAttribute('aria-pressed', 'false');
    }
  };

  buttons.forEach((button) =>
    button.addEventListener('click', () => {
      stop();
      render(button.dataset.year ?? year);
    })
  );
  play?.addEventListener('click', () => {
    if (timer !== undefined) {
      stop();
      return;
    }
    const years = data.freeze.years;
    let index = 0;
    render(years[index]);
    play.textContent = 'Pause';
    play.setAttribute('aria-pressed', 'true');
    timer = window.setInterval(() => {
      index += 1;
      if (index >= years.length) {
        stop();
        return;
      }
      render(years[index]);
    }, 1100);
  });

  bindPanel(svg, root.querySelector<HTMLElement>('[data-freeze-info]'), (id) => {
    const unit = byMember.get(id);
    if (!unit) return '';
    const { people, ratio } = perSeat(unit, year, data.freeze.total[year]);
    const share =
      ratio >= 1
        ? `${Math.round((ratio - 1) * 100)}% more`
        : `${Math.round((1 - ratio) * 100)}% fewer`;
    return `${unit.name}, ${year}: ${unit.seats} ${unit.seats === 1 ? 'seat' : 'seats'}, ${lakh(people)} people per MP, ${share} than the national average.`;
  });
  render(year);
}

const SEAT_CAPTIONS: Record<SeatView, string> = {
  now: 'Seats today, fixed on the 1971 Census since 1976.',
  after:
    'After the 50% rise every State and UT grows by the same factor, so the shares, and this map, do not change.',
  byPop: 'Seats gained or lost if today’s 543 seats followed the 2011 population.',
};

export function initSeatsMap(root: ParentNode, data: DelimData): void {
  const svg = root.querySelector('[data-map="seats"]');
  if (!svg) return;
  const byId = new Map(data.units.map((unit) => [unit.id, unit]));
  const tabs = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-view]'));
  const caption = root.querySelector<HTMLElement>('[data-seats-caption]');
  const legends = Array.from(root.querySelectorAll<HTMLElement>('[data-legend]'));
  let view: SeatView = 'now';

  const render = (next: SeatView): void => {
    view = next;
    shapes(svg).forEach((el) => {
      const unit = byId.get(el.getAttribute('data-st') ?? '');
      if (!unit) return;
      if (view === 'byPop') setBin(el, 'c', changeBin(unit.byPop - unit.now));
      else setBin(el, 's', seatBin(unit.now));
    });
    tabs.forEach((tab) => tab.setAttribute('aria-pressed', String(tab.dataset.view === view)));
    legends.forEach((legend) => {
      legend.hidden = legend.dataset.legend !== (view === 'byPop' ? 'change' : 'seats');
    });
    if (caption) caption.textContent = SEAT_CAPTIONS[view];
  };

  tabs.forEach((tab) =>
    tab.addEventListener('click', () => render((tab.dataset.view as SeatView) ?? 'now'))
  );
  bindPanel(svg, root.querySelector<HTMLElement>('[data-seats-info]'), (id) => {
    const unit = byId.get(id);
    if (!unit) return '';
    const change = unit.byPop - unit.now;
    const sign = change > 0 ? `+${change}` : change < 0 ? `−${-change}` : 'no change';
    return `${unit.name}: ${unit.now} today, ${formatSeats(unit.after)} after the 50% rise, ${unit.byPop} by 2011 population (${sign}).`;
  });
  render(view);
}

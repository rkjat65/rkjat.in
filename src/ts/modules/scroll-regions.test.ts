import { describe, it, expect, beforeEach } from 'vitest';
import { initScrollRegions } from './scroll-regions';

describe('initScrollRegions', () => {
  beforeEach(() => {
    document.body.innerHTML = '';
  });

  it('makes each table box focusable and names it after the caption', () => {
    document.body.innerHTML =
      '<div class="fc-scroll"><table><caption class="sr-only">All 28 states</caption></table></div>';
    expect(initScrollRegions()).toBe(1);
    const box = document.querySelector('.fc-scroll')!;
    expect(box.getAttribute('tabindex')).toBe('0');
    expect(box.getAttribute('role')).toBe('region');
    expect(box.getAttribute('aria-label')).toBe('All 28 states');
  });

  it('falls back to a generic name when the table has no caption', () => {
    document.body.innerHTML = '<div class="fc-scroll"><table></table></div>';
    initScrollRegions();
    expect(document.querySelector('.fc-scroll')!.getAttribute('aria-label')).toBe('Table');
  });

  it('does nothing on pages without tables', () => {
    expect(initScrollRegions()).toBe(0);
  });
});

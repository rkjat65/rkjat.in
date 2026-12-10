import { describe, expect, it } from 'vitest';
import catalog from './platforms.json';
// The page list is shared with the Node build scripts, so it lives in plain JavaScript.
import {
  COMPANION_PAGES,
  STATIC_PAGES,
  dataProjects,
  products,
  sitePages,
  sourceFile,
  storyNav,
} from '../../scripts/site-pages.mjs';

describe('one list of projects and data stories', () => {
  it('shows every data project on the home page and Work with me, not a fixed few', () => {
    const ids = dataProjects(catalog).map((item: { id: string }) => item.id);
    expect(ids).toEqual(catalog.filter((item) => item.kind === 'data').map((item) => item.id));
    for (const id of [
      'constituent-assembly',
      'upsc-prelims',
      'prices-rates',
      'union-budget',
      'rupee-reserves',
      'india-trade',
      'seats-taxes-money',
      'india-gdp',
      'delimitation',
      'fiscal-federalism',
      'legislature',
      'healthcare',
      't20-india',
    ]) {
      expect(ids).toContain(id);
    }
  });

  it('lists the newest data stories first', () => {
    const ids = dataProjects(catalog).map((item: { id: string }) => item.id);
    expect(ids.slice(0, 3)).toEqual(['constituent-assembly', 'upsc-prelims', 'prices-rates']);
  });

  it('gives every project a known kind', () => {
    for (const item of catalog) expect(['data', 'product', 'writing']).toContain(item.kind);
    expect(products(catalog).map((item: { id: string }) => item.id)).toEqual([
      'gyangram',
      'crickrida',
    ]);
  });

  it('builds every story page named in the catalog, plus each project page, once', () => {
    const pages = sitePages(catalog);
    expect(new Set(pages).size).toBe(pages.length);
    for (const page of STATIC_PAGES) expect(pages).toContain(page);
    for (const item of catalog) {
      expect(pages).toContain(item.path);
      if (item.story) {
        expect(item.story).toBe(item.url);
        expect(pages).toContain(item.story);
      }
    }
    expect(pages).toContain('/portfolio/seats-taxes-money/');
    for (const page of COMPANION_PAGES) expect(pages).toContain(page);
  });

  it('gives every story a download for the foot of its page', () => {
    for (const item of catalog.filter((entry) => 'story' in entry)) {
      expect(item).toHaveProperty('data');
      expect(item).toHaveProperty('dataLabel');
    }
  });

  it('links each story to the next newer and older story', () => {
    const first = storyNav(catalog, '/portfolio/constituent-assembly/');
    expect(first?.newer).toBeNull();
    expect(first?.older?.id).toBe('upsc-prelims');
    const middle = storyNav(catalog, '/portfolio/india-gdp/');
    expect(middle?.newer?.id).toBe('seats-taxes-money');
    expect(middle?.older?.id).toBe('delimitation');
    const last = storyNav(catalog, '/portfolio/indian-healthcare-analysis/');
    expect(last?.older).toBeNull();
    expect(storyNav(catalog, '/portfolio/tax-devolution/')).toBeNull();
  });

  it('maps a page address to its source file under src/', () => {
    expect(sourceFile('/')).toBe('index.html');
    expect(sourceFile('/platforms/')).toBe('platforms/index.html');
    expect(sourceFile('/portfolio/india-gdp/')).toBe('portfolio/india-gdp/index.html');
    expect(sourceFile('/writing.html')).toBe('writing.html');
  });
});

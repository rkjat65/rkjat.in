/**
 * The one list of pages and projects that the build, the post-build step and the
 * site checks share. Add a project or data story to src/data/platforms.json and it
 * is built, listed in the sitemap and shown on the home page and Work with me.
 *
 * platforms.json fields used here:
 *   kind  - "data" (data stories and tools), "product" or "writing"
 *   story - for a data story built from src/, its page address (the same as url)
 *   data, dataLabel - the story's download and its link text, shown at the foot of the story
 * Data projects appear on the site in the order they are listed: keep the newest first.
 */

/** Pages that are not projects. 404.html is built but kept out of the sitemap. */
export const STATIC_PAGES = ['/', '/writing.html', '/work-with-me.html', '/platforms/', '/about.html', '/contact.html', '/gallery.html'];

/** Pages that belong to a project without being its main story. */
export const COMPANION_PAGES = ['/portfolio/tax-devolution/'];

/** @param {{kind: string}[]} catalog */
export const dataProjects = (catalog) => catalog.filter((item) => item.kind === 'data');

/** @param {{kind: string}[]} catalog */
export const products = (catalog) => catalog.filter((item) => item.kind === 'product');

/** Every page address, once: static pages, data story pages, then one page per project. */
export function sitePages(catalog) {
  const stories = catalog.filter((item) => item.story).map((item) => item.story);
  return [...new Set([...STATIC_PAGES, ...stories, ...COMPANION_PAGES, ...catalog.map((item) => item.path)])];
}

/** The file under src/ that builds a page address. */
export function sourceFile(path) {
  return (path.endsWith('/') ? path + 'index.html' : path).slice(1);
}

/**
 * Links for the foot of a data story: its download, and the next newer and older stories.
 * @template {{name: string, story?: string, data?: string, dataLabel?: string}} T
 * @param {T[]} catalog
 * @param {string} story
 */
export function storyNav(catalog, story) {
  const stories = catalog.filter((item) => item.story);
  const index = stories.findIndex((item) => item.story === story);
  if (index === -1) return null;
  const current = stories[index];
  return { current, newer: stories[index - 1] ?? null, older: stories[index + 1] ?? null };
}

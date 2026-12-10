/**
 * The one list of pages and projects that the build, the post-build step and the
 * site checks share. Add a project or data story to src/data/platforms.json and it
 * is built, listed in the sitemap and shown on the home page and Work with me.
 *
 * platforms.json fields used here:
 *   kind  - "data" (data stories and tools), "product" or "writing"
 *   story - for a data story built from src/, its page address (the same as url)
 * Data projects appear on the site in the order they are listed: keep the newest first.
 */

/** Pages that are not projects. 404.html is built but kept out of the sitemap. */
export const STATIC_PAGES = ['/', '/writing.html', '/work-with-me.html', '/platforms/', '/about.html', '/contact.html', '/gallery.html'];

/** @param {{kind: string}[]} catalog */
export const dataProjects = (catalog) => catalog.filter((item) => item.kind === 'data');

/** @param {{kind: string}[]} catalog */
export const products = (catalog) => catalog.filter((item) => item.kind === 'product');

/** Every page address, once: static pages, data story pages, then one page per project. */
export function sitePages(catalog) {
  const stories = catalog.filter((item) => item.story).map((item) => item.story);
  return [...new Set([...STATIC_PAGES, ...stories, ...catalog.map((item) => item.path)])];
}

/** The file under src/ that builds a page address. */
export function sourceFile(path) {
  return (path.endsWith('/') ? path + 'index.html' : path).slice(1);
}

/**
 * Latest Signals & Systems posts for the static build.
 * The Substack feed is read at build time and joined with the committed archive in
 * posts.json, so essays that have dropped off the feed stay listed with the same
 * number. If the feed can't be reached, the archive alone is used, so a build never
 * fails on the network. Add each new essay to posts.json from time to time.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export interface Post {
  title: string;
  url: string;
  date: string;
  summary: string;
}

const FEED = 'https://rkjat65.substack.com/feed';
const entities: Record<string, string> = {
  amp: '&',
  lt: '<',
  gt: '>',
  quot: '"',
  apos: "'",
  nbsp: ' ',
};

export function decode(text: string): string {
  return text
    .replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')
    .replace(/&#(\d+);/g, (_, code: string) => String.fromCodePoint(Number(code)))
    .replace(/&#x([0-9a-f]+);/gi, (_, code: string) => String.fromCodePoint(parseInt(code, 16)))
    .replace(/&([a-z]+);/gi, (match: string, name: string) => entities[name.toLowerCase()] ?? match)
    .replace(/<[^>]+>/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Parse an RSS 2.0 feed into posts, newest first. Items without a title or https link are skipped. */
export function parseFeed(xml: string): Post[] {
  const items = xml.match(/<item>[\s\S]*?<\/item>/g) ?? [];
  const field = (item: string, tag: string): string =>
    decode(item.match(new RegExp(`<${tag}>([\\s\\S]*?)</${tag}>`))?.[1] ?? '');
  return items
    .map((item) => {
      const published = new Date(field(item, 'pubDate'));
      return {
        title: field(item, 'title'),
        url: field(item, 'link').split('?')[0],
        date: Number.isNaN(published.getTime()) ? '' : published.toISOString().slice(0, 10),
        summary: field(item, 'description').replace(/ — /g, ', '),
      };
    })
    .filter(
      (post) => post.title && post.url.startsWith('https://rkjat65.substack.com/p/') && post.date
    )
    .sort((a, b) => b.date.localeCompare(a.date));
}

export async function loadPosts(root: string): Promise<{ posts: Post[]; source: string }> {
  const snapshot = JSON.parse(readFileSync(resolve(root, 'src/data/posts.json'), 'utf8')) as Post[];
  if (process.env.OFFLINE_POSTS !== '1') {
    try {
      const response = await fetch(FEED, {
        signal: AbortSignal.timeout(8000),
        headers: { 'user-agent': 'rkjat.in site build' },
      });
      if (response.ok) {
        const posts = parseFeed(await response.text());
        if (posts.length)
          return { posts: mergePosts(posts, snapshot), source: 'Substack feed and archive' };
      }
    } catch {
      // Fall back to the committed snapshot below.
    }
  }
  return { posts: mergePosts([], snapshot), source: 'committed snapshot' };
}

/**
 * Join the live feed with the committed archive in posts.json, newest first.
 * The feed lists only recent essays, so older ones come from the archive and keep
 * their place. Where both have an essay, the feed's copy wins.
 */
export function mergePosts(feed: Post[], archive: Post[]): Post[] {
  const byUrl = new Map<string, Post>();
  for (const post of [...archive, ...feed]) byUrl.set(post.url, post);
  return [...byUrl.values()].sort(
    (a, b) => b.date.localeCompare(a.date) || a.url.localeCompare(b.url)
  );
}

/** Number essays from the oldest (No. 1), given a newest-first list. */
export function numberPosts<T extends Post>(posts: T[]): (T & { number: number })[] {
  return posts.map((post, index) => ({ ...post, number: posts.length - index }));
}

const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  return `${day} ${months[month - 1]} ${year}`;
}

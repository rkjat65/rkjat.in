import { describe, expect, it } from 'vitest';
import { decode, formatDate, parseFeed } from './posts';

const feed = `<rss><channel>
<item><title><![CDATA[Older piece]]></title><link>https://rkjat65.substack.com/p/older?utm_source=rss</link><pubDate>Fri, 19 Sep 2026 06:00:00 GMT</pubDate><description><![CDATA[Oil &amp; trade — a <b>table</b>]]></description></item>
<item><title>Newer piece</title><link>https://rkjat65.substack.com/p/newer</link><pubDate>Mon, 24 Nov 2026 06:00:00 GMT</pubDate><description>Hormuz</description></item>
<item><title>Not an essay</title><link>https://example.com/p/elsewhere</link><pubDate>Tue, 25 Nov 2026 06:00:00 GMT</pubDate><description>Skip</description></item>
<item><title></title><link>https://rkjat65.substack.com/p/untitled</link><pubDate>Tue, 25 Nov 2026 06:00:00 GMT</pubDate></item>
</channel></rss>`;

describe('parseFeed', () => {
  it('keeps only titled Substack essays, newest first, without tracking parameters', () => {
    const posts = parseFeed(feed);
    expect(posts.map((p) => p.title)).toEqual(['Newer piece', 'Older piece']);
    expect(posts[1].url).toBe('https://rkjat65.substack.com/p/older');
    expect(posts[0].date).toBe('2026-11-24');
  });

  it('decodes entities, strips tags and replaces spaced dashes in summaries', () => {
    expect(parseFeed(feed)[1].summary).toBe('Oil & trade, a table');
  });

  it('returns an empty list for a feed with no items', () => {
    expect(parseFeed('<rss></rss>')).toEqual([]);
  });
});

describe('decode', () => {
  it('handles numeric and hex entities and leaves unknown ones alone', () => {
    expect(decode('India&#8217;s &#x20B9; &bogus;')).toBe('India’s ₹ &bogus;');
  });
});

describe('formatDate', () => {
  it('formats an ISO date as day, short month and year', () => {
    expect(formatDate('2026-11-24')).toBe('24 Nov 2026');
  });
});

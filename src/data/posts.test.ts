import { describe, expect, it } from 'vitest';
import { decode, formatDate, mergePosts, numberPosts, parseFeed, type Post } from './posts';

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

describe('mergePosts and numberPosts', () => {
  const snapshot: Post[] = [
    {
      title: 'Third',
      url: 'https://rkjat65.substack.com/p/third',
      date: '2026-10-05',
      summary: 'old summary',
    },
    {
      title: 'Second',
      url: 'https://rkjat65.substack.com/p/second',
      date: '2026-09-25',
      summary: '',
    },
    {
      title: 'First',
      url: 'https://rkjat65.substack.com/p/first',
      date: '2026-09-20',
      summary: '',
    },
  ];

  it('keeps essays that have dropped off the feed, so numbers do not drift', () => {
    const feedNow: Post[] = [
      {
        title: 'Fourth',
        url: 'https://rkjat65.substack.com/p/fourth',
        date: '2026-11-24',
        summary: '',
      },
      {
        title: 'Third',
        url: 'https://rkjat65.substack.com/p/third',
        date: '2026-10-05',
        summary: 'new summary',
      },
    ];
    const numbered = numberPosts(mergePosts(feedNow, snapshot));
    expect(numbered.map((p) => [p.title, p.number])).toEqual([
      ['Fourth', 4],
      ['Third', 3],
      ['Second', 2],
      ['First', 1],
    ]);
    expect(numbered[1].summary).toBe('new summary');
  });

  it('gives the same essay the same number whatever the feed holds', () => {
    const fromSnapshot = numberPosts(mergePosts([], snapshot));
    const fromFeed = numberPosts(mergePosts(snapshot.slice(0, 1), snapshot));
    expect(fromFeed).toEqual(fromSnapshot);
    expect(fromSnapshot[0].number).toBe(3);
  });
});

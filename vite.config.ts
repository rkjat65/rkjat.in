import { defineConfig } from 'vite';
import { resolve } from 'node:path';
import handlebars from 'vite-plugin-handlebars';
import catalog from './src/data/platforms.json';
import visuals from './src/data/visuals.json';
import { loadPosts, formatDate, numberPosts } from './src/data/posts';
import { dataProjects, products, sitePages, sourceFile, storyNav } from './scripts/site-pages.mjs';

const site = {
  name: 'Radhakishan Jat',
  identity: "Data storyteller on India's economy and its place in the world.",
  bio: "Radhakishan Jat, data storyteller on India's economy and its place in the world. Writes Signals & Systems; builds GyanGram and Crickrida.",
  email: 'radhakishanjat65@gmail.com',
  substack: 'https://rkjat65.substack.com/',
  subscribe: 'https://rkjat65.substack.com/subscribe',
  x: 'https://x.com/rkjat65',
  linkedin: 'https://www.linkedin.com/in/rkjat65',
  github: 'https://github.com/rkjat65',
};

const platforms = catalog.map((item) => ({
  ...item,
  external: item.url.startsWith('https://'),
  features: item.features.map((feature, index) => ({ ...feature, number: index + 1 })),
}));
// Every page comes from one list shared with the post-build step; see scripts/site-pages.mjs.
const pages = [...sitePages(catalog).map(sourceFile), '404.html'];

export default defineConfig(async () => {
  const { posts: feed, source } = await loadPosts(__dirname);
  console.log(`Signals & Systems: ${feed.length} posts from the ${source}.`);
  const posts = numberPosts(feed).map((post) => ({ ...post, displayDate: formatDate(post.date) }));
  const person = {
    '@type': 'Person', '@id': 'https://rkjat.in/#person', name: site.name, url: 'https://rkjat.in/',
    image: 'https://rkjat.in/images/rk-photo-400.webp', jobTitle: 'Data storyteller', description: site.bio,
    address: { '@type': 'PostalAddress', addressLocality: 'Bengaluru', addressCountry: 'IN' },
    knowsAbout: ['India trade data', 'Energy markets', 'Data visualisation', 'Public policy research', 'EdTech products'],
    sameAs: [site.substack, site.x, site.linkedin, site.github],
  };

  return {
    root: 'src', base: '/', publicDir: '../public',
    build: {
      outDir: '../dist', emptyOutDir: true, sourcemap: false,
      rollupOptions: { input: Object.fromEntries(pages.map((page) => [page.replace(/[^a-z0-9]/gi, '-'), resolve(__dirname, 'src', page)])) },
    },
    plugins: [handlebars({
      partialDirectory: resolve(__dirname, 'src/components'),
      context(pagePath: string) {
        const platform = platforms.find((item) => pagePath.endsWith(item.path));
        const path = platform?.path ?? pagePath.replace(/index\.html$/, '');
        const story = platforms.find((item) => item.story && pagePath.endsWith(sourceFile(item.story)));
        const schema = platform
          ? { '@context': 'https://schema.org', '@type': 'WebPage', name: platform.name, description: platform.description, url: `https://rkjat.in${platform.path}`, about: { '@type': 'CreativeWork', name: platform.name, url: platform.url.startsWith('/') ? `https://rkjat.in${platform.url}` : platform.url }, author: { '@id': 'https://rkjat.in/#person' }, isPartOf: { '@id': 'https://rkjat.in/#website' } }
          : { '@context': 'https://schema.org', '@graph': [{ '@type': 'WebSite', '@id': 'https://rkjat.in/#website', url: 'https://rkjat.in/', name: site.name, description: site.identity, publisher: { '@id': 'https://rkjat.in/#person' } }, person] };
        return {
          site, year: new Date().getFullYear(), analyticsId: 'G-4V7XW1QPZ8',
          canonicalPath: path, platforms, platform, platformCount: platforms.length,
          relatedPlatforms: platforms.filter((item) => item.id !== platform?.id).slice(0, 3),
          dataProjects: dataProjects(platforms),
          featuredStory: dataProjects(platforms)[0], moreStories: dataProjects(platforms).slice(1),
          storyNav: story ? storyNav(platforms, story.story!) : null,
          builds: products(platforms),
          posts, latestPost: posts[0], recentPosts: posts.slice(1, 4), postCount: posts.length,
          visuals, featuredVisuals: [visuals[9], visuals[7], visuals[6], visuals[10]],
          structuredData: `<script type="application/ld+json">${JSON.stringify(schema).replace(/</g, '\\u003c')}</script>`,
        };
      },
    })],
    resolve: { alias: { '@': resolve(__dirname, 'src'), '@modules': resolve(__dirname, 'src/ts/modules'), '@css': resolve(__dirname, 'src/css'), '@components': resolve(__dirname, 'src/components') } },
    server: { port: 3000, open: false }, preview: { port: 4173, open: false },
  };
});

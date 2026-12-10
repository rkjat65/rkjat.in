# rkjat.in

The personal site of Radhakishan Jat: data stories on Indian public finance and politics, the Signals & Systems essays, and the products he builds.

Live at [rkjat.in](https://rkjat.in).

## How the site is built

- **Stack:** Vite, TypeScript and Handlebars partials. No front-end framework.
- **Source:** pages live in `src/`, shared partials in `src/components/`, styles in `src/css/site.css`. Files in `public/` are copied as they are.
- **Hosting:** GitHub Pages. `.github/workflows/ci.yml` lints, tests and builds every push, deploys `master`, and rebuilds once a day at 06:00 IST so new essays appear.
- **Essays:** pulled from the Substack feed at build time and merged with `src/data/posts.json`, which keeps older essays the feed no longer carries. Essay numbers count from the oldest essay, so they never change when the feed moves.

```sh
npm ci
npm run dev        # local server
npm test           # unit tests
npm run lint
npm run build      # type check, build, finalize and run the site checks
OFFLINE_POSTS=1 npm run build   # build without the Substack feed
```

`npm run build` ends with `scripts/check-site.mjs`, which fails the build when a page loses its title, description or canonical link, a link points nowhere, or a data project is missing from the home page or Work with me.

## Adding a data story

All projects are listed once, in `src/data/platforms.json`. The home page, Work with me, the platforms page, the sitemap and the site checks all read from it.

1. Add an entry near the top: data stories are kept newest first.
   - `kind`: `data` for a data story, `product` for an app, `writing` for the essay series.
   - `story`: the path of the story page, when it has one (for example `/portfolio/india-gdp/`).
2. Add the story page under `src/portfolio/<name>/index.html` and its platform page under `src/platforms/<name>.html`.
3. If the story has a Python build, put it in `scripts/data/<name>/`. Each script writes the JSON in `src/data/` and the chart partials the page uses.

## Folders

| Folder | What it holds |
| --- | --- |
| `src/` | Site pages, partials, styles and data |
| `public/` | Files served as they are, including the older Legislature, Healthcare and Tax devolution pages |
| `scripts/` | Build helpers and the Python builds for each data story |
| `analysis/` | Notebooks, raw data and notes behind the older projects. Kept in the repo, not published on the site |

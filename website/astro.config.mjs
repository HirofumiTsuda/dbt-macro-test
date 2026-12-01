// The documentation site (#97): Starlight over the Markdown of ../docs, the README and the changelog.
// `prepare.py` writes src/content/docs from those files before the build; they stay plain Markdown
// that reads on GitHub.
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';

const site = process.env.SITE_URL ?? 'https://hirofumitsuda.github.io';
const base = process.env.BASE_PATH ?? '/dbt-macro-test';
// the image that a link to the site shows (docs/images/social-preview.png, copied by prepare.py)
const previewImage = `${site}${base}/images/social-preview.png`;

export default defineConfig({
  site,
  base,
  integrations: [
    starlight({
      title: 'dbt-macro-test',
      description:
        "Unit tests for dbt macros, including macros that merge, insert or delete, written as YAML and run by dbt's own unit tests.",
      head: [
        { tag: 'meta', attrs: { property: 'og:image', content: previewImage } },
        { tag: 'meta', attrs: { name: 'twitter:image', content: previewImage } },
      ],
      customCss: ['./src/styles/theme.css'],
      components: { ThemeProvider: './src/components/ThemeProvider.astro' },
      expressiveCode: { themes: ['github-dark', 'github-light'] },
      social: [
        { icon: 'github', label: 'GitHub', href: 'https://github.com/HirofumiTsuda/dbt-macro-test' },
      ],
      editLink: { baseUrl: 'https://github.com/HirofumiTsuda/dbt-macro-test/edit/main/docs/' },
      sidebar: [
        { label: 'Home', slug: '' },
        { label: 'Guide', slug: 'guide' },
        { label: 'Spec reference', slug: 'spec' },
        { label: 'Design', slug: 'design' },
        { label: 'Changelog', slug: 'changelog' },
        {
          label: 'Project',
          items: [
            { label: 'Releasing', slug: 'releasing' },
            { label: 'Design log', slug: 'history/design-log' },
          ],
        },
      ],
      plugins: [starlightLinksValidator()],
    }),
  ],
});

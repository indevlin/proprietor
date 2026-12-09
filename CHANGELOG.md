# Proprietor CHANGELOG

Last updated: 20261209

---

## Unreleased

### Added: Proprietor
- Desktop app (PySide6): businesses side by side, a Home page with quick actions and checks, editors for pages, news, software, products, customers, orders and business details, brand colours with a live sample and contrast checks, website settings with menu and home-page layout, and a Features page to turn plugins on and off.
- Workspaces: one folder per business with business.toml, brand/, records/, site/ and documents/.
- Plugins: brand, site, catalog, software and documents, with an entry point group for add-ons.
- Static site generator: Markdown, shortcodes, taxonomies, feeds, sitemap, image resizing, live-reload preview, rsync publishing, Jinja themes with site overrides; the standard theme.
- Records, pricing and documents carried over from mdocket: orders copy a product's recipe when created, money is Decimal, quotes/invoices/receipts/worksheets render to PDF in the brand's colours and fonts.
- brand.toml as the brand's source; brand.css is written from it.
- `migrate-hugo`: converts a Hugo site (config, content, brand CSS, fonts, custom head/foot partials, Font Awesome icons) into a workspace; the site's own layouts are listed, not copied.
- Build scripts for Linux, macOS and Windows, using the active Python environment rather than creating one; scripts/rename.py.
- Qt from PySide6-Essentials only.

### Added: the site's version in each page
- The standard theme writes `<meta name="version">` from the site's `version` file (site/version, else the workspace's).

### Fixed: document styles
- The document stylesheet was HTML-escaped inside the PDF templates, so quoted font names never applied.

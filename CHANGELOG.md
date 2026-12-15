# Proprietor CHANGELOG

Last updated: 20261215

---

## Unreleased

### Changed: the website engine is a submodule
- The site generator, its themes, the icon set and the TOML and front matter helpers moved to Pressroom, at `vendor/pressroom`. Run `git submodule update --init` after pulling.
- Sites build as before. The generator tag now names Pressroom, and links in feeds are absolute.
- A `date` in the future now holds a page back until then; `publish` and `expire` set times exactly.
- `[deploy] host` publishes on a schedule; `target` still copies the site to a folder.
- Plugins write site files with `builder.write(path, data)`, and can supply `default_home(ws)`.

### Added: Proprietor
- Desktop app (PySide6): businesses side by side, a Home page with quick actions and checks, editors for pages, news, the catalog, customers, orders and business details, brand colours with a live sample and contrast checks, website settings with menu and home-page layout, and a Features page to turn plugins on and off.
- Workspaces: one folder per business with business.toml, brand/, records/, site/ and documents/.
- Plugins: brand, site, catalog and documents, with an entry point group for add-ons.
- Static site generator: Markdown, shortcodes, taxonomies, feeds, sitemap, image resizing, live-reload preview, rsync publishing, Jinja themes with site overrides; the standard theme.
- Records, pricing and documents carried over from mdocket: orders copy a product's recipe when created, money is Decimal, quotes/invoices/receipts/worksheets render to PDF in the brand's colours and fonts.
- brand.toml as the brand's source; brand.css is written from it.
- `migrate-hugo`: converts a Hugo site (config, content, brand CSS, fonts, custom head/foot partials, Font Awesome icons) into a workspace; the site's own layouts are listed, not copied.
- Build scripts for Linux, macOS and Windows, using the active Python environment rather than creating one; scripts/rename.py.
- Qt from PySide6-Essentials only.

### Added: one catalog with categories
- Software and products are one catalog: items in records/catalog/, categories in records/catalog.toml, nested as deep as needed.
- Each top-level category has a kind (software, made to order, general) that decides its items' fields and page layout; an item can override it.
- Every category has its own page at its path (/software/applications/), with filter chips for its subcategories; items keep URLs under their top-level category.
- The Catalog page: a category tree beside the item list, categories added and edited in place, and a form that shows the fields of the item's kind.
- `catalog list` prints the tree; `catalog migrate` moves records/software and records/products in, keeping their URLs, with redirects from the old /categories/<name>/ pages. `migrate-hugo` writes catalog records directly.
- Section feeds include pages in subsections.

### Added: local builds
- `site build --local` writes the site with relative links to dist/site-local/, to open from disk.

### Added: the site's version in each page
- The standard theme writes `<meta name="version">` from the site's `version` file (site/version, else the workspace's).

### Fixed: document styles
- The document stylesheet was HTML-escaped inside the PDF templates, so quoted font names never applied.

# Proprietor CHANGELOG

Last updated: 20261221

---

## Released in 20261221

### Changed: the Sponsor button
- It comes from the indevlin organisation's defaults; this repository's `.github/FUNDING.yml` is gone.

### Removed: macOS
- No macOS build any more: releases are for Linux and Windows. Proprietor may still run on macOS from the source, but nothing is done for it there.
- The macOS application bundle, its settings folder under `~/Library/Application Support` and its documentation are gone. Settings are where Linux keeps them.

### Changed: workflows
- `.github/workflows/tests.yml` runs the tests on Linux and Windows on every push to dev.
- Release builds only from a tag on a commit main has. A run on a branch, or on a tag main doesn't have, stops before building.

### Changed: built on
- indevlin-appkit 20261221
- indevlin-conduits 20261221

### Changed: Pressroom is a separate program
- The website is handed to the `pressroom` program: **Open in Pressroom**, **Preview**, **Check** and **Publish** in the new **Website** panel, the Website menu and the dashboard. Pressroom is found on the PATH, or asked for once and remembered.
- `proprietor site WORDS` runs `pressroom -s BUSINESS WORDS`. `proprietor check` includes what `pressroom check` finds.
- The business's name, contact details and features are written into `site.toml`, under `[owner]` and `plugins`, whenever they change.
- Pressroom's own panels for pages, news, settings and the rest are in Pressroom's window now, and its help in its own Help menu.

### Changed: the catalog and the brand are Proprietor's
- The **Catalog** and **Brand** panels, and `proprietor catalog` and `proprietor brand`, are part of Proprietor. `catalog.toml`, `brand.toml` and each item carry `format = 1`; a file a newer version wrote is never written over.

### Changed: underneath
- `vendor/pressroom` is gone. The window's shell, icons and terminal parts come from `vendor/indevlin-appkit`, and the file formats from `vendor/indevlin-conduits`.
- The plugin API is version 3: plugins have `initialise`, `add_cli`, `panels` and `checks`; the website hooks are Pressroom's.
- Smaller binary: no Paramiko, mdit-py-plugins or Pressroom's themes.

## Released in 20261218

**20261218: Initial Public Release.** Everything below is part of it.

### Added: light and dark
- **View → Colours** chooses Light, Dark or the system's setting. `PROPRIETOR_THEME` does the same for one run.
- Pressroom brings six new themes and the accessibility work on `standard`; see its CHANGELOG.

### Added: a log to send with a problem
- `--debug` (or `PROPRIETOR_DEBUG=1`) writes everything Proprietor does to a log file, and says where, leaving out passwords, keys, tokens and other secrets. See docs/problems.md.

### Added: disclaimer
- **Help → About** and the new DISCLAIMER file say Proprietor comes with no warranty and no liability.

### Changed: documentation
- Every command and option is documented, and a test keeps it so.

### Changed: the window is the default everywhere
- The binary opens the window with nothing after it, as the source does. With no desktop, as over SSH, it lists the commands.

### Changed: open source
- Proprietor is under the MIT License.
- Releases for Linux, Windows and macOS are built on GitHub, with checksums.
- The documentation has pictures, in the Help window too, and is copied to the wiki.
- The submodule's address is on GitHub, so anyone can clone it.

### Changed
- Websites end their footer with **Built with Pressroom**. **Site settings** turns it off.

### Changed: builds
- A build is kept only after it has run a few commands and opened its window.
- The macOS build is an application. On Windows a double-click shows no console, and commands in a terminal print as before.
- On Linux the binary uses the system's own font libraries, so a newer system's font settings work.
- Files and output are UTF-8 on every system.

### Fixed
- The Brand panel and the `brand` command were missing when business.toml didn't list `brand`, which is always on.

### Changed: built on
- pressroom 20261218

## Released in 20261216

### Changed: trees in place of lists
- Orders are in folders by state, with finished ones by year. Dragging an order, or its menu, moves it to another state. This replaces the menu that filtered the list.
- Pages, News and the catalog are trees of folders, from Pressroom. Pages, folders, items and categories move by dragging, and published addresses redirect.
- **Categories and tags** is a new panel under Website.

### Changed: building
- `scripts/build.sh` and `build.ps1` put the executable, an archive and checksums in `dist/`, and take the same options: `--deps`, `--check`, `--clean`, `--no-archive`, `--install` and `--prefix`.
- Windows builds have an archive and checksums too.

### Fixed
- In the built application on Linux, programs it starts (ssh, git, the PDF viewer) no longer get its own copies of libraries.

### Changed: the window is laid out by what you do
- The sidebar has Home, then Sell (Orders, Customers, Catalog), Website, and Business (Details and billing, Brand, Features).
- Home lists open orders with what is owed and when they're due, and what the website does next.
- An order's form has its customer, lines, delivery, discount, tax, payments, documents and history, with totals as you type. Before, only the title and state could be changed there.
- Checks, previews, publishing and PDFs no longer hold the window up.

### Changed: the website, the catalog and the brand are Pressroom's
- Their code moved to `vendor/pressroom`, and this application shows Pressroom's own panels, settings, commands and help. New ones appear when the submodule moves.
- The submodule is used even when another Pressroom is installed, and its interface version is checked.
- The catalog works without a website. Orders no longer need a website or a catalog.
- `proprietor site` takes every Pressroom command: `schedule`, `queue`, `glyphs`, `cutaway`, `settings` and the rest. `proprietor new` is now `proprietor site new`.
- Add-ons: `API_VERSION` is 2. `Panel` has a group, and comes from `pressroom.api`.

### Added
- A terminal interface, `proprietor tui`, for orders, customers, payments and documents, with the website's on a key.
- Documentation in the window's Help menu, under `?` in the terminal interface, and as `proprietor help`.
- `proprietor list` shows the businesses this computer knows.

### Fixed
- A note on an order is kept when its state doesn't change.
- An order from an item with no recipe has a line at the listed price. It was empty.
- Saving an order no longer adds a blank line to its file each time.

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

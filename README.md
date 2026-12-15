# Proprietor

Small-business management for people who run one (or several): the
website, a catalog of what you make, sell or publish, customers and orders, the
quotes, invoices and receipts, and the brand that ties them together. A
desktop app first, with a command line beside it.

Everything is plain files in one folder per business — Markdown with YAML
front matter, TOML settings — so it opens in any editor, diffs in git and
syncs between machines.

## Running

```sh
git submodule update --init           # the website engine, vendor/pressroom
pip install -r requirements.txt
python run.py                         # the app
python run.py --help                  # the command line
```

Python 3.12+. PDF documents use WeasyPrint, which needs Pango and Cairo
(see docs/packaging.md).

## Building

```sh
./scripts/build.sh --deps             # Linux, macOS: installs requirements-dev.txt first
./scripts/build.sh                    # dist/Proprietor-<version>-linux (+ .tar.gz), or -macos.zip
.\scripts\build.ps1 -Deps             # Windows: dist\Proprietor-<version>-windows.exe
```

The build scripts use $PYTHON, else the active virtual environment, else
python3 on PATH; they create no environment of their own. They check the
Python packages and native libraries, build with PyInstaller,
smoke-test the binary and name it.

## A workspace

A business (or a personal brand) is a folder with a `business.toml`:

```
business.toml   name, contact details, which features are on
brand/          brand.toml -> brand.css; logo/, fonts/
records/        catalog.toml (categories), catalog/, customers/, orders/
site/           site.toml, content/, static/, templates/
documents/      generated PDFs, by year
build/ dist/    made by the app; dist/site is the finished website
```

Formats: docs/workspace.md.

## Features (plugins)

| Plugin | What it does |
|---|---|
| brand | colours, fonts and logos; writes brand.css for the site, documents and the brand's own logo tools |
| site | pages and news; builds, previews and publishes the website |
| catalog | items in a tree of categories, each top-level category of a kind (software, made to order, general); a page for every item and category |
| documents | customers, orders, and quote/invoice/receipt/worksheet PDFs |

A business turns on what it needs (Features page, or `[plugins] enabled`
in business.toml). More can be added as Python packages registering under
the `proprietor.plugins` entry point group: docs/plugins.md.

## The website

`proprietor -w <workspace> site build` writes the finished site to
`dist/site/`; `site build --local` writes a copy with relative links to
`dist/site-local/`, to open from disk without a server.


Sites are built by Pressroom, a submodule in `vendor/pressroom`: Markdown,
shortcodes, taxonomies, feeds, responsive images, themes, a live preview and
scheduled publishing. Plugins add catalog pages, brand styles and home page
blocks to it.

A site overrides any theme template in `site/templates/`, and adds to the page
head and footer with `partials/head_extra.html` and `partials/foot_extra.html`.
Home pages are made of blocks chosen in site.toml (`home = [...]`).
docs/sites.md, and vendor/pressroom/docs/ for the engine.

```sh
proprietor -w ~/business/INDEVLIN site serve      # preview at http://127.0.0.1:1313/
proprietor -w ~/business/INDEVLIN site publish    # build and rsync
proprietor migrate-hugo ~/old/hugo-site ~/business/NEW --name "New Co"
```

## Icons

Interface and site icons come from the glyphs set inside the engine. In
templates: `{{ glyph('mail') }}`; in pages: `{{< glyph "mail" >}}`.

## Renaming

The name lives in `src/proprietor/identity.py` and nowhere else in the
code; the package uses relative imports throughout.

```sh
python scripts/rename.py --dry-run "New Name"
python scripts/rename.py "New Name"
```

## Tests

```sh
python -m pytest
```

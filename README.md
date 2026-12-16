# Proprietor

Small-business management for people who run one (or several): the
website, a catalog of what you make, sell or publish, customers and orders, the
quotes, invoices and receipts, and the brand that ties them together. A
window, a terminal interface and commands.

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
([docs/packaging.md](docs/packaging.md)).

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

## Documentation

Start at [docs/index.md](docs/index.md). The same pages are in the window's Help menu,
under `?` in the terminal interface, and in `proprietor help`.

The website, the catalog and the brand are Pressroom's, a submodule in
`vendor/pressroom`. What it adds appears here when the submodule moves:
[docs/plugins.md](docs/plugins.md).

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

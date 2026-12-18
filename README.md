# Proprietor

[![Release](https://img.shields.io/github/v/release/indevlin/proprietor?style=flat-square)](https://github.com/indevlin/proprietor/releases)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-blue?style=flat-square)](docs/start.md)
[![License](https://img.shields.io/github/license/indevlin/proprietor?style=flat-square)](LICENSE)
[![Discord](https://img.shields.io/badge/Discord-Indevlin-5865F2?style=flat-square)](https://discord.indevlin.com)

Runs a small business, or several: what you make, sell or publish, customers and
orders, the quotes, invoices and receipts, the website, and the brand that ties them
together. A window, a terminal interface and commands.

![Orders in their states, with an order's form](docs/images/orders.png)

- Orders from first quote to final receipt, with payments, discounts, delivery and
  sales tax.
- Recipes: what a thing costs to make, from its materials and time.
- Quotes, invoices, receipts and worksheets as PDFs, in your colours and fonts.
- A website with a catalog, news and pages, published to any web host or on a schedule.
- Everything is plain files in one folder per business, Markdown and TOML, so it opens in
  any editor, diffs in git and syncs between computers. There's no account and no service.

| | |
|---|---|
| ![What needs doing](docs/images/home.png) | ![An invoice](docs/images/invoice.png) |
| ![An item in the catalog](docs/images/catalog.png) | ![The terminal interface](docs/images/terminal.png) |

The website, the catalog and the brand are
[Pressroom](https://github.com/indevlin/pressroom), which is built in. For a website and
nothing else, use that by itself.

## Install

Download the archive for Linux, Windows or macOS from the
[releases page](https://github.com/indevlin/proprietor/releases), unpack it, and run
`proprietor`. With nothing after it, it opens the window.
[Getting started](docs/start.md) has the details for each system.

## Documentation

Start at [docs/index.md](docs/index.md). The same pages are in the window's Help menu,
under `?` in the terminal interface, in `proprietor help`, and on the
[wiki](https://github.com/indevlin/proprietor/wiki).

## Building and testing

```sh
git clone --recurse-submodules https://github.com/indevlin/proprietor.git
cd proprietor
scripts/build.sh --deps               # one binary, in dist/
python3 -m pytest
```

PDFs need Pango on the computer that builds it. That, the options, Windows and macOS, and
how releases are made are in [docs/packaging.md](docs/packaging.md).

The name is in `src/proprietor/identity.py` and nowhere else in the code. For a fork with
its own, `python3 scripts/rename.py --dry-run "New Name"`.

## Questions and bugs

Run it with `--debug` to get a log to attach: it leaves out passwords, tokens and keys.
See [docs/problems.md](docs/problems.md).


Questions, bug reports and ideas are welcome on the Indevlin Discord,
**[discord.indevlin.com](https://discord.indevlin.com)**, or by email to
support@indevlin.com.

## License

Proprietor is open source, under the [MIT License](LICENSE). What it's built on keeps its own
licenses, listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Disclaimer

Proprietor is provided "as is", without warranty of any kind, express or implied, including the warranties of merchantability, fitness for a particular purpose and non-infringement. In no event shall Indevlin, LLC or the authors be liable for any claim, damages or other liability, including loss of data, work or income, arising from the use of or inability to use Proprietor, whether in an action of contract, tort or otherwise. It is not accounting, tax or legal advice. You are responsible for checking every price, total, tax and document before you rely on it or send it, and for keeping copies of your records.

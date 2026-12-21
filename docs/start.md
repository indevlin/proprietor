# Getting started

## Installing

1. Get the archive for your system from the
   [releases page](https://github.com/indevlin/proprietor/releases) and unpack it.
2. Open it:

| | |
|---|---|
| Linux | `./install.sh` puts the `proprietor` command in `~/.local/bin` and an entry in the menu. Or run `./proprietor` where it is |
| Windows | double-click `proprietor.exe`. If SmartScreen stops it, **More info**, then **Run anyway** |

The programs aren't signed with a Windows certificate, which is why Windows asks.
[How to check a download](packaging.md#checking-a-download).

To run it from the source instead, or build it yourself: [Building it](packaging.md).

Proprietor is made and used on Linux. Each release is built, started and given
a few commands on both before it's published, but hasn't been used for long on Windows.

## A first business

In the window, **New business**: its name, what it needs, and a folder. Or:

```sh
proprietor init ~/business/LARKFIELD 'Larkfield Joinery'
```

Then, in this order:

1. **Details and billing**: name, address, sales tax, how you are paid. These go on
   every document.
2. **Brand**: colours, fonts and a logo.
3. **Catalog**: what you sell. This is worth doing without a website too, because
   orders are started from it.
4. **Customers**, then **Orders**.
5. **Website**, if you want one.

## Turning things on and off

**Business > Features** has the website, the catalog, and orders and invoices. A
business can have any of them. Turning one off hides it and deletes nothing.

## Three interfaces

```sh
proprietor             # the window
proprietor tui         # full screen in a terminal
proprietor orders      # commands
```

They work on the same files, so you can change between them at any time. With no desktop to
open a window on, as over SSH, `proprietor` lists its commands.

## More than one business

Each has its own folder. The name at the top of the sidebar changes between them.

## Help

Every page here is in the window's Help menu, under `?` in the terminal interface, and
in `help`. So are the pages about the website.

```sh
proprietor help
proprietor help orders
proprietor help sales tax
proprietor site help
```

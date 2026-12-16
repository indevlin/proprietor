# Getting started

## Installing

A built Proprietor is one file: run it. From the source folder:

```sh
git submodule update --init
python3 -m pip install -r requirements.txt
python3 run.py
```

PDFs are made by WeasyPrint, which needs Pango and Cairo on the computer:
[Building it](packaging.md) lists the packages. Everything else works without them.

Proprietor is tested on Linux. Nothing in it is particular to Linux, but Windows and
macOS have not been tried yet.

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

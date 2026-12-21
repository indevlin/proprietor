# Catalog, brand and website

The catalog and the brand are Proprietor's own. The website is a
[Pressroom](https://github.com/indevlin/pressroom) site in the business's `site/` folder:
Pressroom writes, builds, previews and publishes it, and is installed beside Proprietor.
Its own help covers the website in full: **Help** in Pressroom's window, or `pressroom help`.

## The catalog

What you make, sell or publish, in categories. Orders are started from it, with a
website or without one. With one, Pressroom gives each item a page.

Costs never reach the website. A page is made only of the fields the website knows, and a
recipe's materials appear by name alone.

```sh
proprietor catalog                       # every item, by category
proprietor catalog migrate --dry-run     # what moving old software and products records would change
```

## The brand

`brand/` holds one set of colours, fonts and logos. Documents and the website both read it,
so they always match. A site kept somewhere else can use the same folder: in that site's
`site.toml`, `brand = "../LARKFIELD/brand"`. There's only one file, so nothing has to be
kept in step.

```sh
proprietor brand            # the colours and fonts
proprietor brand check      # colours too close together to read
proprietor brand css        # brand.css written again from brand.toml
```

![The Brand panel](images/brand.png)

## The website

The **Website** panel, the Website menu and the dashboard open the site in Pressroom,
preview it and publish it. **Open in Pressroom** starts Pressroom's window on the site, for
pages, news, settings and themes.

The first time, Proprietor looks for `pressroom` on the PATH. When it isn't there it asks
where it is, and remembers the answer.

```sh
proprietor site                          # every website command
proprietor site preview
proprietor site new post 'Open again'
proprietor site check
proprietor site publish
proprietor site help publishing
```

`proprietor site WORDS` is `pressroom -s BUSINESS WORDS`. Before any of them, the business's
name, contact details and features go into `site.toml`, under `[owner]` and `plugins`, so
the site shows what Proprietor knows.

`proprietor check` includes what `pressroom check` finds.

## Only a website

A site that has no orders or customers behind it needs nothing from Proprietor: open its
folder in Pressroom. The folders are the same, so a site can start there and become a
business later, by adding a `business.toml`.

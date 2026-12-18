# Catalog, brand and website

These come from [Pressroom](https://github.com/indevlin/pressroom), which is inside Proprietor. Its own help covers them in full:
**The website** in the Help menu, or `proprietor site help`.

## The catalog

What you make, sell or publish, in categories. Orders are started from it, with a
website or without one. With one, each item gets a page.

Costs never reach the website. A page is made only of the fields the website knows, and a
recipe's materials appear by name alone.

## The brand

`brand/` holds one set of colours, fonts and logos. Documents and the website both read it,
so they always match. Pressroom on its own can use the same folder, for a site kept
somewhere else: in that site's `site.toml`, `brand = "../LARKFIELD/brand"`. There's only one
file, so nothing has to be kept in step.

![The Brand panel](images/brand.png)

## The website

```sh
proprietor site                          # every website command
proprietor site preview
proprietor site new post 'Open again'
proprietor site check
proprietor site publish
proprietor site settings deploy.target sftp://me@example.com/var/www/site
```

A command works as it does in Pressroom, with `proprietor site` in place of `pressroom`.

The footer ends with **Built with Pressroom**. **Site settings** turns that off, or
`proprietor site settings credit false`.

## Pages, categories and tags

**Pages** is a tree of everything on the site. Drag pages and folders to move them, and
right-click for the rest. **Categories and tags** makes, renames, nests and joins them, and
files pages under them. `proprietor site help organising` has the details, and the commands.

## Only a website

A site that has no orders or customers behind it needs nothing from Proprietor: open its
folder in Pressroom. The folders are the same, so a site can start there and become a
business later, by adding a `business.toml`.

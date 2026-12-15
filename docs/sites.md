# Websites

Sites are built by the engine in vendor/pressroom; its docs/sites.md and
docs/themes.md cover scheduling, page folders, content types and themes. This
page is what a workspace uses and adds.

## site/site.toml

```toml
title = "Indevlin"
base_url = "https://www.indevlin.com/"
theme = "standard"
language = "en-us"
description = "One sentence for search engines."
tagline = ""
footer = "&copy; {Year} [Indevlin, LLC](/)"
notice = ""
robots = true
home = ["hero", "new_releases", "news", "software", "software_filters"]

[[menu]]
name = "Software"
url = "/software/"

[taxonomies]
category = "categories"
tag = "tags"

[params.software]            # free-form, read by templates as site.params
newReleaseTag = "New Releases"
filters = [{ taxonomy = "tags", term = "New Releases" }]   # chips after the subcategories

[mounts]                     # files outside the site, for shortcodes
"policies/edld.md" = "../../../projects/indevlin/EDLD/docs/PRIVACY.md"

[deploy]                     # or host = "root@server" to publish on a schedule: vendor/pressroom/docs/usage.md
target = "user@host:/var/www/example.com/"
chown = "www-data:www-data"
options = ["-az", "--delete"]
```

## Content

`site/content/` holds pages (`about.md`), sections (folders, titled by
`_index.md`) and the home page (`_index.md`). Front matter: title,
linkTitle, description, date, draft, weight, slug, url, aliases, layout,
tags, categories, build (render/list: never), sitemap (disable). Other
files are copied as they are.

Plugins add pages. The catalog adds a page per category at its path
(/software/, /software/applications/) and a page per item under its
top-level category (/software/edld/). A site/content/<path>/_index.md at a
category's URL titles that category's page and gives it text.

## Templates

Lookup, first found wins, site before theme before plugin:

| Page | Templates |
|---|---|
| home | home.html |
| section | `<layout>.html`, `<section>/list.html`, list.html |
| page | `<section>/<layout>.html`, `<layout>.html`, `<section>/single.html`, single.html |
| term | `<taxonomy>/taxonomy.html`, taxonomy.html |
| taxonomy | `<taxonomy>/terms.html`, terms.html |

Context: `page` (title, link_title, description, date, params, content,
summary, url, pages, regular_pages, ancestors, get_terms(), term) and
`site` (title, config, params, menu, business, social, pages,
regular_pages(section), get_page(path), has(section), file_exists(path),
taxonomies, plus helpers plugins add). Filters: rel_url, abs_url,
markdownify, plainify, date_long, iso_date, truncate_text, urlize,
humanize, by_date, by_weight, srcset, urlquery. Global: glyph(name).

Home blocks are `blocks/<name>.html`. Shortcodes are
`shortcodes/<name>.html` (seeing args, kw, inner, page, site) or Python
functions a plugin registers.

## Building

```sh
proprietor -w <workspace> site build           # dist/site/, what publish uploads
proprietor -w <workspace> site build --local   # dist/site-local/, relative links, open index.html from disk
proprietor -w <workspace> site serve           # preview with live reload on :1313
```

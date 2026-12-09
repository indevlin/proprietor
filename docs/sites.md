# Websites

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
filters = [{ taxonomy = "categories", term = "Applications" }]

[mounts]                     # files outside the site, for shortcodes
"policies/edld.md" = "../../../projects/indevlin/EDLD/docs/PRIVACY.md"

[deploy]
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

Plugins add pages: products under /catalog/, software under /software/.

## Templates

Lookup, first found wins, site before theme before plugin:

| Page | Templates |
|---|---|
| home | home.html |
| section | `<section>/list.html`, list.html |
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

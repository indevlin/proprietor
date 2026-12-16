# Coming from Hugo

```sh
proprietor migrate-hugo ~/old/hugo-site ~/business/NEW --name 'New Co'
```

makes a business's folder from a Hugo site, or adds the site to one that's there. The old
folder isn't changed.

| From | To |
|---|---|
| `hugo.yaml` | `site/site.toml`, and contact details in `business.toml` |
| the brand's CSS | `brand/brand.toml` |
| `static/fonts/` | `brand/fonts/` |
| `content/software/`, `content/catalog/` | `records/catalog/`, with categories |
| the rest of `content/` and `static/` | `site/content/`, `site/static/` |
| `custom_head.html`, `custom_foot.html` | `site/templates/partials/head_extra.html`, `foot_extra.html` |

The site's own layouts and shortcodes aren't carried over; the report at the end lists
them. Then:

```sh
proprietor -w ~/business/NEW check
proprietor -w ~/business/NEW site preview
```

## Files in a workspace's site

[Pressroom's help](website.md) has `site.toml`, front matter, schedules, templates and
themes. What a business adds:

- `{{< business >}}` in a page prints the details from `business.toml`.
- The catalog's templates are `catalog/category.html`, `catalog/product.html` and
  `catalog/software.html`. One of the same name in `site/templates/` replaces it.
- `site/content/PATH/_index.md` at a category's address gives that category's page its
  text.
- `site/templates/partials/head_extra.html` and `foot_extra.html` go in every page.

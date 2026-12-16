# Features and add-ons

Features are plugins. The brand is always on; the website, the catalog, and orders and
invoices are turned on and off for each business. The brand and the catalog come from
Pressroom, and its `docs/plugins.md` has their side of it.

## Writing one

A plugin is a `Plugin` subclass (src/proprietor/plugins/__init__.py). Every
hook is optional; the website ones come from the engine's `SitePlugin`:

| Hook | Returns |
|---|---|
| `initialise(ws)` | creates the folders and files a new workspace needs |
| `taxonomies(ws)` | `{singular: plural}` added to the site |
| `site_pages(ws, builder)` | extra `Page`s |
| `site_ready(builder)` | after pages are collected and linked, before rendering |
| `site_helpers(builder)` | functions templates call as `site.<name>()` |
| `site_css(ws, builder)` | stylesheet URLs added after brand.css |
| `write_assets(ws, builder)` | files written into the site output |
| `default_home(ws)` | home page blocks used until site.toml lists its own |
| `home_blocks()` | `HomeBlock`s offered under Site settings > Front page |
| `shortcodes()` | `{name: function(call, builder) -> html}` |
| `template_dir()` / `static_dir()` | default: `templates/` and `static/` beside the module |
| `add_cli(subparsers)` | commands; handlers are `func(args, ws)` |
| `panels()` | `Panel`s for the window's sidebar; `group` is the heading they go under: `Sell`, `Website`, `Business`, or one of your own |
| `checks(ws)` | problems, as sentences |

Built-ins live in src/proprietor/plugins/. Add-ons are separate packages
registering a class (or instance) under the entry point group in
identity.PLUGIN_GROUP:

```toml
[project.entry-points."proprietor.plugins"]
shipping = "my_package.shipping:ShippingPlugin"
```

An add-on whose `api` differs from `plugins.API_VERSION` is skipped.

## How Pressroom fits in

`vendor/pressroom` is a submodule, and is used even when another copy is installed.
`engine.API` is the version of `pressroom.api` this code is written for, checked when it starts.

The window and the commands show Pressroom's own lists of panels, menu entries, settings,
commands and help pages. Moving the submodule to a newer Pressroom brings what it added,
under **Website**, with nothing to change here. If its `API` number has gone up, starting says
so, and this application needs a change first.

```sh
git -C vendor/pressroom fetch
git -C vendor/pressroom checkout main
git add vendor/pressroom
```

`Workspace` is the host: `catalog_params` gives product pages the names of a recipe's
materials, and `catalog_extras` puts **Recipe and costs** in the catalog's form.

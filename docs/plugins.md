# Features and add-ons

Features are plugins. The brand is always on; the website, the catalog, and orders and
invoices are turned on and off for each business. Pressroom shows the brand and the catalog
on the website; its `docs/plugins.md` has that side of it.

## Writing one

A plugin is a `Plugin` subclass (src/proprietor/plugins/__init__.py). Every
hook is optional:

| Hook | Returns |
|---|---|
| `initialise(ws)` | creates the folders and files a new workspace needs |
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

Something for the website belongs in a Pressroom plugin; it's listed under `plugins` in
`site.toml`, and `Workspace.sync_site` keeps any it doesn't know about.

## How Pressroom fits in

Proprietor writes `site.toml`, `brand/` and `records/catalog/` in the formats defined in
`vendor/indevlin-conduits`, and hands the site to the `pressroom` program
(src/proprietor/handoff.py): its window, `preview`, `check`, `build` and `push`. Nothing of
Pressroom's is imported. The window's shell, icons and the terminal interface's parts come
from `vendor/indevlin-appkit`.

```sh
git submodule update --remote vendor/indevlin-appkit vendor/indevlin-conduits
git add vendor/indevlin-appkit vendor/indevlin-conduits
```

`catalog_extras` on `Workspace` puts **Recipe and costs** in the catalog's form.

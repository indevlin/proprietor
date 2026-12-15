# Plugins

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
| `home_blocks()` | `HomeBlock`s offered on the Website page |
| `shortcodes()` | `{name: function(call, builder) -> html}` |
| `template_dir()` / `static_dir()` | default: `templates/` and `static/` beside the module |
| `add_cli(subparsers)` | commands; handlers are `func(args, ws)` |
| `panels()` | `Panel`s for the window's sidebar |
| `checks(ws)` | problems, as sentences |

Built-ins live in src/proprietor/plugins/. Add-ons are separate packages
registering a class (or instance) under the entry point group in
identity.PLUGIN_GROUP:

```toml
[project.entry-points."proprietor.plugins"]
shipping = "my_package.shipping:ShippingPlugin"
```

An add-on whose `api` differs from `plugins.API_VERSION` is skipped.

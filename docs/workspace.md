# Files and formats

## business.toml

```toml
[business]
name = "Larkfield Joinery"
legal_name = "Larkfield Joinery LLC"
kind = "business"              # or "personal"
email = "support@example.com"
phone = "(555) 010-0142"
address = """
1 Main St
Town, IL 60000"""
hours = "By appointment"
website = "https://www.example.com/"
currency_symbol = "$"

[plugins]
enabled = ["catalog", "documents", "site"]

[social]                       # used by the business shortcode and footers
github = "https://github.com/..."

[tax]                          # documents plugin
rate = 0.0625
jurisdiction = "IL"

[payment]
provider = "PayPal"
url = "https://paypal.me/..."
note = ""
terms = "Due on receipt"

[documents.invoice]            # which sections each document shows
materials = true
payments = true
balance = true
pay_links = true
```

## brand/brand.toml

```toml
name = "Larkfield Joinery"

[colors]
color1 = "#f6f1e7"   # page background
color2 = "#2d2a24"   # text
color3 = "#d9cfbb"   # borders, panels
color4 = "#8a4b22"   # headings, links
accent = "#3c6e62"
paper = "#ece4d3"    # inset surfaces
muted = "#6b6353"
ok = "#2f6b4f"
danger = "#a3392c"
logo-ink = "#6f3a18" # any other name is kept and written as --name

[colors.dark]        # optional
enabled = false
color1 = "#1d1a15"

[fonts]
primary = '"Lexend", system-ui, sans-serif'
mono = '"JetBrains Mono", ui-monospace, monospace'
weight-body = "400"

[[fonts.face]]       # files in brand/fonts/
family = "Lexend"
weight = 400
style = "normal"
file = "Lexend-400.woff2"

[vars]               # anything else; color-scheme is written as a property
color-scheme = "dark"

[logo]               # files in brand/logo/, by role
mark = "larkfield-mark.svg"
lockup = "larkfield-lockup.svg"
```

brand/brand.css is written from this file (Brand page, or `brand css`).
Logo tools a brand keeps in brand/tools/ read brand.css.

## Records

Markdown files with front matter; `format` and `kind` say what they are.

- `records/catalog.toml` — the categories, one table per path, in order:
  `[categories."Software"]` with `kind` (software | made-to-order |
  general, top level only, inherited below), and optional `slug`,
  `description`, `weight`, `aliases`, `image`.
- `records/catalog/**.md` — kind item: `title`, `linkTitle`, `category`
  ("Software/Applications"), optional `type` (overrides the category's
  kind), `description`, `tags`, `draft`, then the fields of its kind:
  software — `platforms`, `software` (tagline, url, url_label, links, icon,
  hero, images, version, license, requires, privacy, price, related),
  `sale`; made-to-order and general — `listing` (price, price_from,
  price_note, sku, stock, sold_out, lead_time, dimensions, finish, weight,
  shipping, images, featured, order_url), and for made-to-order `materials`
  and `lines` (the recipe; never published). An item's URL is its top-level
  category's URL plus its path below `records/catalog/<top-level slug>/`.
  `catalog migrate` moves the older records/software and records/products
  here.
- `records/customers/<id>.md`: `name`, `email`, `phone`, `address`, `notes`.
- `records/orders/<id>.md`: `title`, `status`, `opened`, `due`, `customer` (copied in),
  `materials` and `lines` ([Orders and recipes](orders.md)), `shipping`, `discount`
  (`amount` or `percent`), `tax` (`rate`, `jurisdiction`), `payments` (`date`, `amount`,
  `method`, `reference`), and `history`.

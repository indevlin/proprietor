# Workspace files

## business.toml

```toml
[business]
name = "Suburban Woodshop"
legal_name = "Suburban Woodshop LLC"
kind = "business"              # or "personal"
email = "support@example.com"
phone = "(847) 555-0100"
address = """
1 Main St
Town, IL 60000"""
hours = "By appointment"
website = "https://www.example.com/"
currency_symbol = "$"

[plugins]
enabled = ["brand", "site", "catalog", "documents"]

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
name = "Indevlin"

[colors]
color1 = "#d8d9d8"   # page background
color2 = "#161e17"   # text
color3 = "#c9d2ca"   # borders, panels
color4 = "#066728"   # headings, links
accent = "#55b389"
paper = "#e6e6e4"    # inset surfaces
muted = "#526154"
ok = "#17673f"
danger = "#a32626"
logo-ink = "#078233" # any other name is kept and written as --name

[colors.dark]        # optional
enabled = false
color1 = "#121913"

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
mark = "indevlin-mark.svg"
lockup = "indevlin-lockup.svg"
```

brand/brand.css is written from this file (Brand page, or `brand css`).
Logo tools a brand keeps in brand/tools/ read brand.css.

## Records

Markdown files with front matter; `format` and `kind` say what they are.

- `records/products/<id>.md` — kind product: title, summary, tags, `listing`
  (what the website shows: price, price_from, price_note, category, blurb,
  stock, sold_out, lead_time, dimensions, finish, weight, shipping, sku,
  images, featured, order_url), `materials` and `lines` (the recipe; never
  published), `draft`.
- `records/software/**.md` — kind software: see the software plugin's
  module docstring.
- `records/customers/<id>.md`, `records/orders/<id>.md` — see records/models.py.

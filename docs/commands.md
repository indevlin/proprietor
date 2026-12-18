# Commands

`proprietor -w FOLDER COMMAND`, or `proprietor --workspace FOLDER COMMAND`. Without `-w` it's the business whose folder you are in, else
the last one opened. With nothing after it, `proprietor` opens the window.

| Command | |
|---|---|
| `gui`, `tui` | [the window](window.md), [the terminal interface](terminal.md) |
| `init FOLDER NAME [--kind business\|personal] [--plugins LIST]` | starts a business |
| `list` | the businesses this computer knows |
| `orders [--status STATE]` | orders and their totals |
| `order [--product ID] [--customer ID] [--title T] [--id ID]` | starts an order |
| `status ORDER STATE [--note N]` | `quote`, `accepted`, `building`, `completed` or `canceled` |
| `render ORDER [--document KIND]` | `quote`, `invoice`, `receipt` or `worksheet` |
| `customer NAME [--email E] [--phone P] [--address A]` | adds a customer |
| `catalog [list\|migrate]`, `brand [show\|check\|css]` | the [catalog and the brand](website.md) |
| `site …` | every website command |
| `check` | looks for problems in everything |
| `plugins` | the features, and which are on |
| `migrate-hugo SOURCE FOLDER --name NAME [--brand-css FILE]` | [from a Hugo site](sites.md); `--brand-css` names the brand stylesheet when hugo.yaml doesn't mount it |
| `help [PAGE or WORDS]` | this documentation |

Settings are a list of businesses, in `~/.config/proprietor/settings.toml`
(`%APPDATA%\Proprietor` on Windows, `~/Library/Application Support/Proprietor` on macOS).
`PROPRIETOR_CONFIG_DIR` moves it.

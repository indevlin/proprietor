# Orders and recipes

## From quote to receipt

| State | Means | Usually needs |
|---|---|---|
| Quote | offered, not agreed | a quote |
| Accepted | agreed | an invoice, often for a deposit |
| In progress | being made | |
| Completed | delivered | a receipt |
| Canceled | not going ahead | |

Each change goes in the order's history with its time and your note.

An order copies what it needs when it starts. Raising a price in the catalog, or the
cost of a material, never changes an order that's there already. A customer's details are
copied too: while an order is a quote it follows changes to them when you save it, and
afterwards it keeps what was agreed.

## What a line costs

A line either has a price each, or is priced from its materials and time.

**Materials and time…** shows both as text:

```yaml
materials:
  walnut:
    label: Walnut
    model: volume
    unit: board_foot
    cost: 14.50          # what you pay, for each unit
    markup: 1.4          # 1.4 charges 40% more than it cost
  hinges: {label: Brass hinges, model: unit, unit: each, cost: 6, markup: 1.2}

lines:
  - name: Pen box
    qty: 2
    costs:
      - {part: sides, material: walnut, qty: 4, dims: {t: 0.5, w: 3, l: 10}}
      - {part: lid hinges, material: hinges, qty: 2}
    time:
      - {name: Making, hours: 2.5, rate: 45}
```

Costs and time are for **one** of the line; `qty` multiplies them. With a `price`, the
line charges that, and its costs still count towards your margin.

| `model` | `unit` | Measured by |
|---|---|---|
| `unit` | `each` | `qty` alone |
| `flat` | `each` | once, whatever the size |
| `length` | `inch`, `foot`, `yard`, `meter`, `mm` | `dims: {l: }` in inches, or `measure` |
| `area` | `sq_inch`, `sq_foot` | `dims: {w: , l: }` in inches, or `measure` |
| `volume` | `cu_inch`, `board_foot`, `cu_foot` | `dims: {t: , w: , l: }` in inches, or `measure` |
| `weight` | `gram`, `kilogram`, `ounce`, `pound` | `measure`, in grams |
| `time` | `hour`, `minute`, `day` | `measure`, in hours |

Underneath, the dialog says what it comes to as you type. A catalog item made to order
has the same thing, called its recipe, and an order started from the item begins with it.
An item with no recipe is ordered at its listed price.

## Discounts, delivery and tax

Delivery is added before the discount. A discount in money is used instead of one in
percent when there are both. Sales tax is on what's left, and a new order has the rate from
**Details and billing**.

## Documents

Quotes, invoices, receipts, and a worksheet for yourself with every cost on it. They
use the brand's colours, fonts and logo, and go in `documents/`, by year. Which parts each
one shows is in `business.toml`: [Files and formats](workspace.md).

![An invoice](images/invoice.png)

```sh
proprietor customer 'Hana Reyes' --email hana@example.com
proprietor order --product pen-box --customer hana-reyes
proprietor orders --status quote
proprietor status 2026-1216 accepted --note 'deposit received'
proprietor render 2026-1216 --document invoice
```

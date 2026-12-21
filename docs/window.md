# The window

`proprietor` by itself opens it. The sidebar has four parts. What a business doesn't use isn't there.

| | |
|---|---|
| **Home** | open orders, what the website does next, and anything wrong |
| **Sell** | Orders, Customers, Catalog |
| **Website** | Pages, News, Categories and tags, Icons, Schedule, Publish, Site settings |
| **Business** | Details and billing, Brand, Features |

**Preview** and **Publish**, at the bottom, are for the website.

![Home](images/home.png)

## Orders

Orders are in folders by state: Quotes, Accepted, In progress, Completed and Canceled, with
the last two by year. Drag an order to another state, or right-click it. Each shows its total
and when it's due.

![An order](images/orders.png)

An order's form follows the sale: who it's for, what's being sold, what's been paid,
its documents, and its history. The totals change as you type. The button at the top
right moves it to its next state, and saves it.

- **Add from the catalog…** copies an item's recipe, or its price, into the order.
- **Materials and time…** shows what a line's price is made of:
  [Orders and recipes](orders.md).
- **Record a payment** fills in today and what's left to pay.
- **Make the PDF** saves the order first, then opens the document.

## Customers

Below each customer's details are their orders. **Start an order** begins one for them.

![A customer](images/customers.png)

## Catalog, Brand, Website

**Catalog** and **Brand** edit what's in `records/catalog/` and `brand/`. The catalog's form
has one more section here, **Recipe and costs**, for things made to order. It's never
published.

**Website** opens the site in Pressroom, previews it, checks it and publishes it; see
[Catalog, brand and website](website.md).

![An item in the catalog](images/catalog.png)

## Light and dark

**View → Colours** picks **Light**, **Dark**, or **Same as the desktop**, which is where
it starts. When the desktop doesn't say, it's light. The choice is kept, and used from
the next time Proprietor opens. `PROPRIETOR_THEME=light` or `dark` in the environment wins over it
for that run. The dark colours are the same in Cutaway, Pressroom and Proprietor.

## Keys

| | |
|---|---|
| Ctrl+N, Ctrl+O | new business, open a business |
| Ctrl+Shift+O | start an order |
| Ctrl+S | save |
| Ctrl+Shift+P, Ctrl+Shift+U | preview, publish |
| F1, Ctrl+Shift+H | help, search the help |

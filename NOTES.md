# Grubhub campus-card balance PoC — findings

## What the reference repo does

Reviewed https://github.com/sawyershoemaker/grubhub-mcp (`src/grubhub_mcp/`):

- `auth.py` — email/password login (`POST /auth/login`) and an OTP flow
  (`POST`/`PUT /auth/confirmation_code`) against `https://api-gtm.grubhub.com`.
  Both set `auth_token` (from `session_handle.access_token`) and `diner_udid`
  (from `credential.ud_id`/`udid`) from the response.
- `tools/payments.py::get_campus_card_balances` — calls
  `GET /tapingo/payments/{diner_udid}/campus-cards/v2/cards-balances`,
  polling while `is_polling_required` is set, and returns `cards[].tenders[]`
  with generic `name`/`balance`/`currency` fields.
- `tools/meal_plan.py` — **this is the only USC-specific code**: hardcoded
  USC retail-swipe dollar values and "CarolinaCard"/"Meal Plan Dollars"/
  "Carolina Cash" labels used purely for display/estimation hints. It does
  not filter, gate, or alter the actual API call or response.

**Conclusion:** the balance-retrieval call itself is school-agnostic. It is
Grubhub's generic "Campus Dining" (formerly Tapingo) tender-balance endpoint,
keyed only by the authenticated diner's id, not by school. `grubhub_balance_poc.py`
strips the USC framing and calls the same endpoint directly.

## Is UofL supported?

**Confirmed yes** — ran against a real UofL-linked Grubhub account and the
endpoint returned balances, parsed successfully by the script's `summarize`/
`categorize` logic.

The script prints the **raw response** specifically so you can inspect actual
field names (they won't necessarily be "Flex Points" or "Cardinal Cash"
verbatim) and adjust `KEYWORDS` in `grubhub_balance_poc.py` if needed.

## Limitations

- Private/reverse-engineered API — no stability guarantee; Grubhub can change
  or remove these endpoints without notice.
- OTP flow is implemented per the reference repo's shape (`csrf_token` +
  `confirmation_code`); if UofL/Grubhub enforces a different 2FA challenge
  (e.g. SMS) for your account, that path isn't handled.
- No token refresh or session persistence — by design, to keep the PoC's
  scope to "can we read balances," and to avoid writing auth tokens to disk.
- Only balance *reading* was implemented/tested, per the task's scope — no
  order placement, payment, or account-modification code paths exist.

## Restaurant/menu retrieval (separate from balances)

Reviewed the same reference repo's `tools/search.py` and `tools/restaurant.py`
(not previously checked -- the PoC above only looked at `tools/payments.py`).
Unlike the balance endpoint, these are **unconfirmed against a real account**:

- `search_campus_restaurants` -> `GET /restaurants/search/search_listing` with
  `locationMode=CAMPUS`, `location=POINT({lng} {lat})`, `facetSet=umamiV6`,
  plus paging/sort params.
- `get_menu`/`get_restaurant` -> `GET /restaurants/v4/{restaurant_id}` with
  `orderType=standard&hideUnavailableMenuItems=true`.

`grubhub_menu_poc.py` calls these exact paths (same interactive, read-only auth
flow as `grubhub_balance_poc.py`) but **has not been run against a real UofL
account yet** -- unlike the balance PoC, this is not confirmed to work.

Run it with `python3 grubhub_menu_poc.py` (needs `requests` installed). It:
- logs in interactively (password or OTP), same as the balance PoC -- no
  credentials are hardcoded or saved;
- searches restaurants with `locationMode=CAMPUS` at the UofL coordinates you
  enter (defaults to `38.2131, -85.7585` -- double check this) -- `DELIVERY`
  mode was tried too in an earlier run (just returned ordinary nearby
  delivery restaurants, nothing campus-specific) and has been removed;
- **also searches by name** (`queryText=<name>`, still `locationMode=CAMPUS`)
  for each of the real UofL Belknap dining locations confirmed via
  `louisville.mydininghub.com`'s public sitemap (`KNOWN_RESTAURANT_NAMES` in
  the script) -- since that site has no Grubhub mention, searching by the
  real names Grubhub's index is more likely to actually find a match than
  blind location search alone; for each name it now pages through up to
  `MAX_PAGES_PER_NAME` (5) pages of results, stopping as soon as it finds an
  entry whose name is an exact match, since Grubhub's search isn't an exact
  name match and a real chain can be buried many results deep (or genuinely
  absent -- e.g. Chick-fil-A is known to skip most third-party delivery
  apps in many markets, which may explain why it hasn't turned up);
- fetches full menus for up to 30 of the restaurants found across all of the
  above;
- saves every raw response as JSON under
  `./grubhub_poc_output/<timestamp>/` (the location search in
  `search_campus.json`, name searches under `search_by_name/<slug>.json`,
  each restaurant's menu under `menus/<id>.json`, plus a `summary.json`
  index) -- nothing sensitive, safe to share/reference, and gitignored so it
  won't get committed.

Note: `mydininghub.com` (UofL/Aramark's own dining platform, separate from
Grubhub) gave real restaurant names/locations/hours/accepted-payment-methods
with no login required, but showed no itemized menu/prices in a plain fetch
(may be client-side rendered; unconfirmed). `backend/app/menu/catalog_data.py`
now uses these real names, but menu items/prices there are still simulated --
this script's job is to find out whether Grubhub can supply real ones.

### Results from running it (2026-12-19)

- **`GET /restaurants/v4/{id}` fully works and returns rich data**: real
  categories, items, prices (in cents), availability, and customization
  groups/options with `min_choice_options`/`max_choice_options` and per-option
  price deltas -- confirmed on multiple real restaurants (e.g. Taco Bell,
  Panda Express, Starbucks). This maps cleanly onto our existing
  `Restaurant`/`MenuCategory`/`MenuItem`/`CustomizationGroup`/
  `CustomizationOption` models.
- **Neither `locationMode=CAMPUS` nor `queryText=<name>` search found UofL's
  specific on-campus dining-hall vendor instances.** `CAMPUS` mode just
  returned ordinary nearby delivery restaurants (e.g. Taco Bell 0.58mi away),
  not a campus-dining-program listing. Name search did real but loose
  matching (querying "chick-fil-a" returned "Indi's Chicken",
  "Krispy Krunchy Chicken", etc. -- no exact match at all) -- of our 8
  catalog restaurant names, only two got an **exact** name match: a real
  "Starbucks" (id `8332736`, 3103 S 3rd St, 0.67mi from the coords used) and
  a real "Panda Express" (id `11589432`, 4913 Dixie Hwy, 4.81mi away).
  Neither is confirmed to be the actual in-building UofL kiosk -- just a
  same-brand location elsewhere in Louisville.
- The campus-card balance endpoint lives under `/tapingo/...` (see above),
  a completely different path namespace from `/restaurants/...`. The
  on-campus vendor listing most likely lives under that same `/tapingo/`
  namespace too, which the reference repo's `search.py`/`restaurant.py`
  don't cover -- that would be the next thing to investigate if exact
  on-campus matches matter later.
- **Action taken (first pass)**: pulled real menu data for the exact/near
  matches into `catalog_data.py` -- Starbucks ("Caramel Brulée Latte" w/
  real Size pricing, "Sugar Plum Cheese Danish", "Bacon, Gouda & Egg
  Sandwich"), Panda Express ("Bowl"/"Plate" w/ real Base/Entree
  customization and price deltas), and Subway (exact brand match via
  "SUBWAY®", id `1111664`: "Chicken & Bacon Ranch" w/ real Build/size
  pricing, "Doritos® Chicken Nachos").
- **Action taken (second pass)**: for the 4 restaurants with no brand match
  at all, explicitly chose (per instruction) to keep our chosen restaurant
  name but borrow the closest real nearby restaurant's actual menu/pricing
  anyway, even though the brand doesn't match:
  - "Chick-fil-A" <- real **Taco Bell** (id `918068`, 0.58mi): "Soft Taco"
    w/ real optional Add-Ons pricing, "Nacho Fries".
  - "Einstein Bros. Bagels" <- real **McDonald's** (id `2095755`, 0.24mi,
    the only available match in its own search results): "Quarter Pounder
    with Cheese" w/ real Extra-toppings pricing, "French Fries".
  - "The Ville Grill" <- real **Buffalo Wild Wings GO** (id `12033232`,
    0.67mi): "Bone-In Wings" w/ real wing-count pricing, "All-American
    Cheeseburger".
  - "Global Eats" <- real **QDOBA Mexican Eats** (id `6148032`, 0.55mi):
    "Street Style Chicken Tacos", "Hand-Crafted Guacamole & Chips" w/ real
    size pricing.
  - **Exception**: "Zen Sushi" was deliberately left untouched (still
    fully invented "Spicy Tuna Roll"/"California Roll"/"Edamame") because
    its exact structure, option names, and prices are directly asserted on
    by `backend/tests/test_menu_provider.py` and `test_ordering.py` --
    swapping it would require rewriting those tests' numbers too, and
    wasn't done without discussing that tradeoff first. Its closest real
    candidate (Kabuki Japanese Hibachi Truck, id `7604984`, thematically a
    good fit) is unused for this reason.
  - "Burrito Bowl" on Global Eats was also kept as-is (same reason --
    `test_item_from_another_restaurant_rejected` references it by name).

### Superseded by `flexshare_all_restaurant_menus.json` (2026-12-19)

All of the above (borrowed-from-a-different-chain workarounds) was made
unnecessary by a much better source: `flexshare_all_restaurant_menus.json`
at the repo root -- real menus for **9 UofL Student Activities Center
locations** (`2100 S Floyd St`, confirmed on-campus, not just a same-brand
location elsewhere), captured via screen recordings of the actual Grubhub
campus-ordering app on 2026-12-19. This is a *more* authoritative source
than anything the API-search PoC scripts found, since it's confirmed
on-campus rather than "closest real match we could find."

`backend/app/menu/catalog_data.py`'s `CATALOG` for these 9 restaurants is
now generated **programmatically and in full** from a bundled copy of that
file (`backend/app/menu/campus_menus.json`) via `_load_campus_menu_restaurants()`
-- every one of its 319 items, across every category and captured
`modifier_groups`, is converted and included; nothing is hand-picked or
subsetted. (An earlier pass had hand-transcribed only ~2-4 representative
items per restaurant -- that's been replaced by this full, automatic
conversion, per explicit instruction that the JSON is the source of truth.)
Starbucks, Subway, and The Ville Grill aren't covered by that file (not
confirmed on-campus); they're `_MANUAL_RESTAURANTS` in the same module,
still the Grubhub-API-sourced data described above, kept alongside the 9
confirmed on-campus ones -- 12 restaurants, 326 items total.

Backend tests (`test_menu_provider.py`, `test_ordering.py`) and the e2e
smoke test were updated to match the real Zen Sushi ("CYO Poke Bowl - 1
Protein", "California Maki", "Seaweed Salad") and Global Eats ("BYO Burrito
Bowl" with real Proteins/Toppings/Add-ons pricing) data -- this is now the
locked-in final state, not a placeholder.

Notes on this source: it has no `is_available`/stock-out concept (static
screen capture), so `_UNAVAILABLE_OVERRIDES` in `catalog_data.py` marks one
item per restaurant unavailable as this app's own simulated example. Two
items (`BYO Burrito Bowl`, `CYO Poke Bowl - 1 Protein`) had real captured
`modifier_groups`; everything else is a flat item with no customization
since the recordings didn't open those items' modifier dialogs. If the root
`flexshare_all_restaurant_menus.json` is ever updated, re-copy it to
`backend/app/menu/campus_menus.json` (the bundled copy the backend actually
reads, since only `./backend` is mounted into the backend Docker
container) and reseed/reset.

Record here once run: whether `locationMode=CAMPUS` returned real UofL
results (vs. empty, wrong school, or an error), and the actual field names
for restaurant id/name, menu item name/description/price, and customization
groups/options -- the script's own best-effort list parsing
(`_find_restaurant_list`) may need adjusting once the real shape is known, but
the raw files are saved regardless so nothing is lost if it guesses wrong.
`app/menu/grubhub_provider.py` stays unimplemented (raises on every call)
until this is confirmed and the saved output has been used to build it.

## Security

- No credentials are hardcoded; email/password (or email/OTP) are entered
  interactively (`input()` / `getpass.getpass()`, which doesn't echo).
- The access token is held only in memory for the process lifetime; it is
  never printed, logged, or written to disk.
- `CLIENT_ID` is the public Android app's client id (pulled from the APK by
  the reference repo's author), not a secret tied to any account.

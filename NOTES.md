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

## Security

- No credentials are hardcoded; email/password (or email/OTP) are entered
  interactively (`input()` / `getpass.getpass()`, which doesn't echo).
- The access token is held only in memory for the process lifetime; it is
  never printed, logged, or written to disk.
- `CLIENT_ID` is the public Android app's client id (pulled from the APK by
  the reference repo's author), not a secret tied to any account.

#!/usr/bin/env python3
"""
Minimal PoC: can UofL Flex Points / meal swipes / Cardinal Cash be read from
an authenticated Grubhub account?

Based on reverse-engineering notes in https://github.com/sawyershoemaker/grubhub-mcp
The campus-card balance endpoint that repo calls is generic (per-diner, not
per-school) -- the only USC-specific parts of that repo are cosmetic (hardcoded
swipe dollar values and "CarolinaCard" labels in an unrelated helper tool).
This script talks to the same generic endpoint directly, with no USC framing,
so it works for any school if Grubhub returns that school's tenders.

Read-only: does not place orders, add payment methods, or modify the account.
No credentials are hardcoded; the auth token is kept in memory only, never
logged or printed.

See NOTES.md for findings, limitations, and whether UofL is confirmed supported.
"""
from __future__ import annotations

import getpass
import sys
import time
import uuid

import requests

BASE_URL = "https://api-gtm.grubhub.com"
# Public Android app client id (reverse-engineered from the APK, not a user secret).
CLIENT_ID = "ghandroid_Ujtwar5s9e3RYiSNV31X41y2hsK6Kh1Uv7JDrkpS"
USER_AGENT = "Grubhub/2026.24.2 (Android; Android 15)"
BROWSER_ID = str(uuid.uuid4())

KEYWORDS = {
    "flex": "flex_points",
    "swipe": "meal_swipes",
    "meal": "meal_swipes",
    "cardinal cash": "cardinal_cash",
    "dining dollar": "dining_dollars",
    "carolina cash": "carolina_cash",
}


def _headers(token: str | None = None) -> dict:
    h = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "x-gh-browser-id": BROWSER_ID,
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _post(path: str, payload: dict, token: str | None = None) -> dict:
    resp = requests.post(f"{BASE_URL}{path}", json=payload, headers=_headers(token), timeout=30)
    resp.raise_for_status()
    return resp.json() if resp.content else {}


def _put(path: str, payload: dict, token: str | None = None) -> dict:
    resp = requests.put(f"{BASE_URL}{path}", json=payload, headers=_headers(token), timeout=30)
    resp.raise_for_status()
    return resp.json() if resp.content else {}


def _get(path: str, token: str, params: dict | None = None) -> dict:
    resp = requests.get(f"{BASE_URL}{path}", headers=_headers(token), params=params, timeout=30)
    resp.raise_for_status()
    return resp.json() if resp.content else {}


def anon_session() -> dict:
    return _post("/auth/anon", {"brand": "GRUBHUB", "client_id": CLIENT_ID, "scope": "anonymous"})


def login_password(email: str, password: str) -> dict:
    return _post("/auth/login", {"brand": "GRUBHUB", "client_id": CLIENT_ID, "email": email, "password": password})


def send_otp(email: str, token: str) -> dict:
    return _post("/auth/confirmation_code", {"brand": "GRUBHUB", "client_id": CLIENT_ID, "email": email}, token)


def verify_otp(email: str, code: str, token: str, csrf_token: str) -> dict:
    payload = {
        "brand": "GRUBHUB",
        "client_id": CLIENT_ID,
        "email": email,
        "csrf_token": csrf_token,
        "confirmation_code": code,
    }
    return _put("/auth/confirmation_code", payload, token)


def get_session(token: str) -> dict:
    return _get("/session", token)


def extract_session(data: dict) -> tuple[str | None, str | None]:
    handle = data.get("session_handle") or {}
    token = handle.get("access_token") or data.get("auth_token")
    credential = data.get("credential") or {}
    diner_udid = credential.get("ud_id") or credential.get("udid")
    return token, diner_udid


def get_campus_balances(token: str, diner_udid: str, max_polls: int = 6) -> dict:
    path = f"/tapingo/payments/{diner_udid}/campus-cards/v2/cards-balances"
    params = {"mobile_request_id": str(uuid.uuid4())}
    data: dict = {}
    for attempt in range(max_polls + 1):
        data = _get(path, token, params)
        if not data.get("is_polling_required"):
            break
        req_id = data.get("async_balance_request_id")
        if not req_id or attempt >= max_polls:
            break
        params["async_balance_request_id"] = req_id
        delay = int(data.get("polling_interval") or 1000) / 1000
        time.sleep(min(max(delay, 0.0), 4.0))
    return data


def categorize(name: str | None) -> str | None:
    n = (name or "").lower()
    for kw, label in KEYWORDS.items():
        if kw in n:
            return label
    return None


def summarize(data: dict) -> list[dict]:
    rows = []
    for card in data.get("cards") or []:
        for tender in card.get("tenders") or []:
            rows.append(
                {
                    "card": card.get("name"),
                    "tender_name": tender.get("name"),
                    "balance": tender.get("balance"),
                    "currency": tender.get("currency"),
                    "category": categorize(tender.get("name")),
                }
            )
    return rows


def main() -> None:
    print("Grubhub campus-card balance PoC (read-only; places no orders)\n")
    print("Login method:\n  1) Email + password\n  2) Email + one-time code (OTP)")
    choice = input("Choose 1 or 2 [1]: ").strip() or "1"
    email = input("Grubhub email: ").strip()

    try:
        if choice == "2":
            token, _ = extract_session(anon_session())
            if not token:
                sys.exit("[error] could not start anonymous session for OTP flow")
            otp_resp = send_otp(email, token)
            csrf = otp_resp.get("csrf_token")
            if not csrf:
                sys.exit("[error] no csrf_token in OTP response; cannot continue")
            code = input("Enter the one-time code emailed to you: ").strip()
            auth = verify_otp(email, code, token, csrf)
        else:
            password = getpass.getpass("Grubhub password: ")
            auth = login_password(email, password)
    except requests.HTTPError as exc:
        sys.exit(f"[error] authentication failed: {exc}")

    token, diner_udid = extract_session(auth)
    if not token:
        sys.exit("[error] login response had no access token")

    if not diner_udid:
        try:
            _, diner_udid = extract_session(get_session(token))
        except requests.HTTPError:
            pass

    if not diner_udid:
        sys.exit("[error] could not determine diner id; account may need a different auth challenge")

    print(f"\nAuthenticated (diner id resolved). Fetching campus-card balances...\n")

    try:
        data = get_campus_balances(token, diner_udid)
    except requests.HTTPError as exc:
        print(f"[error] campus-card balance request failed: {exc}")
        print("This typically means no campus card is linked, or this school is")
        print("not on Grubhub Campus Dining. See NOTES.md.")
        sys.exit(1)

    print("=== RAW RESPONSE ===")
    import json

    print(json.dumps(data, indent=2))

    rows = summarize(data)
    print("\n=== PARSED BALANCES ===")
    if not rows:
        print("No campus-card tenders returned (empty/no cards). See NOTES.md.")
    for r in rows:
        label = f" [{r['category']}]" if r["category"] else ""
        print(f"- {r['card']}: {r['tender_name']}{label} = {r['balance']} {r['currency'] or ''}")


if __name__ == "__main__":
    main()

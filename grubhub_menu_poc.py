#!/usr/bin/env python3
"""
Investigative PoC: pull real UofL campus restaurants + menus from Grubhub and
save the raw responses to disk so they can be used to build a real
GrubhubMenuProvider (see app/menu/grubhub_provider.py).

This is a separate question from grubhub_balance_poc.py, which only confirmed
the campus-card *balance* endpoint. Restaurant search and menu browsing are a
different part of Grubhub's API. The endpoint paths and params below are
taken directly from https://github.com/sawyershoemaker/grubhub-mcp's
`tools/search.py` and `tools/restaurant.py` (read, not guessed) -- this
script has not yet been confirmed against a real account; that's the point
of running it.

Read-only: does not place orders, add payment methods, or modify the account.
No credentials are hardcoded; auth is interactive (same flow as
grubhub_balance_poc.py). The access token is kept in memory only, never
logged, printed, or saved to disk.

Usage:
    python3 grubhub_menu_poc.py

Everything it finds (restaurant search results + each restaurant's menu) is
saved under ./grubhub_poc_output/<timestamp>/ as JSON -- nothing is printed
in full to the terminal except a short summary, so paste/share the saved
files (not terminal output) for building the real catalog from.
"""
from __future__ import annotations

import getpass
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://api-gtm.grubhub.com"
CLIENT_ID = "ghandroid_Ujtwar5s9e3RYiSNV31X41y2hsK6Kh1Uv7JDrkpS"
USER_AGENT = "Grubhub/2026.24.2 (Android; Android 15)"
BROWSER_ID = str(uuid.uuid4())

# How many restaurants from the search results to fetch full menus for.
MAX_MENUS_TO_FETCH = 30

# How many pages of results to page through per name search, looking for an
# exact match, before giving up on that name (each page is up to 36 results;
# Grubhub's search doesn't do exact name matching, so a real match for a
# given chain can be buried many pages deep, or genuinely not present at all
# if that chain doesn't do Grubhub delivery in this market).
MAX_PAGES_PER_NAME = 5

# Real UofL Belknap campus dining locations, confirmed via
# https://louisville.mydininghub.com's public sitemap (no Grubhub mention
# there -- this list is just used to search Grubhub BY NAME, which is more
# reliable than locationMode=CAMPUS if that mode doesn't recognize this
# school/account).
KNOWN_RESTAURANT_NAMES = [
    "Chick-fil-A",
    "Subway",
    "Panda Express",
    "Einstein Bros. Bagels",
    "Starbucks",
    "Freshens",
    "Zen Sushi",
    "Zoca",
    "The Ville Grill",
    "Prime Grill",
    "Global Eats",
    "502 Eats",
    "Eiffel Pizza",
    "Louie's Corner",
    "Cardinal Corner",
]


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


def extract_session(data: dict) -> tuple[str | None, str | None]:
    handle = data.get("session_handle") or {}
    token = handle.get("access_token") or data.get("auth_token")
    credential = data.get("credential") or {}
    diner_udid = credential.get("ud_id") or credential.get("udid")
    return token, diner_udid


def search_restaurants(
    token: str, latitude: float, longitude: float, location_mode: str, query: str = "", page_num: int = 1
) -> dict:
    """GET /restaurants/search/search_listing -- path/params copied from
    grubhub-mcp's search.py search_restaurants/search_campus_restaurants."""
    params = {
        "location": f"POINT({longitude} {latitude})",
        "locationMode": location_mode,
        "facetSet": "umamiV6",
        "pageSize": 50,
        "pageNum": page_num,
        "hideHateos": "true",
        "searchMetrics": "true",
        "preciseLocation": "true",
        "sortSetId": "umami",
        "countOmittingTimes": "true",
    }
    if query:
        params["queryText"] = query
    return _get("/restaurants/search/search_listing", token, params)


def get_restaurant_menu(token: str, restaurant_id: str, latitude: float | None = None, longitude: float | None = None) -> dict:
    """GET /restaurants/v4/{restaurant_id} -- path/params copied from
    grubhub-mcp's restaurant.py get_menu."""
    params = {"orderType": "standard", "hideUnavailableMenuItems": True}
    if latitude is not None and longitude is not None:
        params["location"] = f"POINT({longitude} {latitude})"
    return _get(f"/restaurants/v4/{restaurant_id}", token, params)


def _find_restaurant_list(search_data: dict) -> list[dict]:
    """Grubhub's search response shape isn't documented anywhere public, so
    this tries a few plausible nesting patterns and falls back to [] --
    the raw JSON is saved to disk regardless, so nothing is lost if this
    guesses wrong; just inspect the saved file and adjust."""
    candidates = [
        search_data.get("results"),
        (search_data.get("search_result") or {}).get("results") if isinstance(search_data.get("search_result"), dict) else None,
        (search_data.get("results") or {}).get("results") if isinstance(search_data.get("results"), dict) else None,
    ]
    for candidate in candidates:
        if isinstance(candidate, list):
            return candidate
    return []


def _extract_restaurant_id(entry: dict) -> str | None:
    restaurant = entry.get("restaurant") if isinstance(entry.get("restaurant"), dict) else entry
    return restaurant.get("id") or restaurant.get("restaurant_id")


def _extract_restaurant_name(entry: dict) -> str | None:
    restaurant = entry.get("restaurant") if isinstance(entry.get("restaurant"), dict) else entry
    return restaurant.get("name")


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "grubhub_poc_output" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Grubhub restaurant/menu PoC (read-only; places no orders)\n")
    print(f"Output will be saved to: {out_dir}\n")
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

    token, _ = extract_session(auth)
    if not token:
        sys.exit("[error] login response had no access token")

    lat_raw = input("UofL campus latitude (e.g. 38.2131) [38.2131]: ").strip() or "38.2131"
    lng_raw = input("UofL campus longitude (e.g. -85.7585) [-85.7585]: ").strip() or "-85.7585"
    latitude, longitude = float(lat_raw), float(lng_raw)

    all_results: dict[str, dict] = {}

    location_mode = "CAMPUS"
    print(f"\nSearching restaurants with locationMode={location_mode}...")
    try:
        search_data = search_restaurants(token, latitude, longitude, location_mode)
    except requests.HTTPError as exc:
        sys.exit(f"[error] search failed for locationMode={location_mode}: {exc}")

    search_file = out_dir / f"search_{location_mode.lower()}.json"
    search_file.write_text(json.dumps(search_data, indent=2))
    print(f"  saved raw response -> {search_file}")

    entries = _find_restaurant_list(search_data)
    print(f"  found {len(entries)} restaurant entries (parsed best-effort; check the raw file if this is 0)")
    all_results[location_mode] = {"search_data_file": str(search_file), "entries": entries}

    by_name_dir = out_dir / "search_by_name"
    by_name_dir.mkdir(exist_ok=True)
    print(f"\nSearching by name for {len(KNOWN_RESTAURANT_NAMES)} known UofL locations (from mydininghub)...")
    for name in KNOWN_RESTAURANT_NAMES:
        slug = name.lower().replace(" ", "_").replace("'", "").replace(".", "")
        all_entries: list[dict] = []
        search_files: list[str] = []
        name_lower = name.strip().lower()
        found_exact = False

        for page_num in range(1, MAX_PAGES_PER_NAME + 1):
            try:
                search_data = search_restaurants(token, latitude, longitude, "CAMPUS", query=name, page_num=page_num)
            except requests.HTTPError as exc:
                print(f"  [error] search for '{name}' page {page_num} failed: {exc}")
                break

            search_file = by_name_dir / (f"{slug}.json" if page_num == 1 else f"{slug}_page{page_num}.json")
            search_file.write_text(json.dumps(search_data, indent=2))
            search_files.append(str(search_file))

            entries = _find_restaurant_list(search_data)
            all_entries.extend(entries)
            if not entries:
                break

            if any((_extract_restaurant_name(e) or "").strip().lower() == name_lower for e in entries):
                found_exact = True
                print(f"  '{name}': exact match found on page {page_num} -> {search_file}")
                break

        print(f"  '{name}': {len(all_entries)} result(s) across {len(search_files)} page(s)"
              f"{' (exact match found)' if found_exact else ' (no exact match)'}")
        all_results[f"name:{name}"] = {"search_data_file": search_files[0] if search_files else "", "entries": all_entries}

    menus_dir = out_dir / "menus"
    menus_dir.mkdir(exist_ok=True)
    menu_summary = []

    known_lower = {n.lower() for n in KNOWN_RESTAURANT_NAMES}

    def _fetch_menu(restaurant_id: str, name: str | None) -> None:
        print(f"\nFetching menu for {name or restaurant_id}...")
        try:
            menu_data = get_restaurant_menu(token, str(restaurant_id), latitude, longitude)
        except requests.HTTPError as exc:
            print(f"  [error] menu fetch failed: {exc}")
            return
        menu_file = menus_dir / f"{restaurant_id}.json"
        menu_file.write_text(json.dumps(menu_data, indent=2))
        print(f"  saved -> {menu_file}")
        menu_summary.append({"restaurant_id": restaurant_id, "name": name, "menu_file": str(menu_file)})

    seen_ids: set[str] = set()

    # Pass 1: fetch every exact name match against our known UofL locations
    # first, regardless of MAX_MENUS_TO_FETCH -- these are the ones that
    # matter most and must not get crowded out by generic search noise.
    print("\n--- Pass 1: fetching exact name matches (uncapped) ---")
    for info in all_results.values():
        for entry in info["entries"]:
            restaurant_id = _extract_restaurant_id(entry)
            name = _extract_restaurant_name(entry)
            if not restaurant_id or restaurant_id in seen_ids:
                continue
            if (name or "").strip().lower() not in known_lower:
                continue
            seen_ids.add(restaurant_id)
            _fetch_menu(restaurant_id, name)

    # Pass 2: fill up to MAX_MENUS_TO_FETCH with whatever else came back
    # (useful context even when it isn't one of our named locations -- it
    # still proves the menu endpoint's response shape for the normalizer).
    print(f"\n--- Pass 2: filling up to {MAX_MENUS_TO_FETCH} total with other results ---")
    fetched = len(seen_ids)
    for info in all_results.values():
        for entry in info["entries"]:
            if fetched >= MAX_MENUS_TO_FETCH:
                break
            restaurant_id = _extract_restaurant_id(entry)
            name = _extract_restaurant_name(entry)
            if not restaurant_id or restaurant_id in seen_ids:
                continue
            seen_ids.add(restaurant_id)
            _fetch_menu(restaurant_id, name)
            fetched += 1

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "latitude": latitude,
        "longitude": longitude,
        "searches": {mode: {"search_data_file": info["search_data_file"], "entry_count": len(info["entries"])} for mode, info in all_results.items()},
        "menus_fetched": menu_summary,
    }
    summary_file = out_dir / "summary.json"
    summary_file.write_text(json.dumps(summary, indent=2))

    print("\n=== Done ===")
    print(f"All output saved under: {out_dir}")
    print(f"Summary: {summary_file}")
    if fetched == 0:
        print("\nNo menus were fetched. Check the search_*.json files directly --")
        print("either no restaurants came back, or _find_restaurant_list() in this")
        print("script guessed the wrong field names for this response shape.")


if __name__ == "__main__":
    main()

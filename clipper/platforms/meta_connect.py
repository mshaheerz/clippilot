"""Connect Instagram + Facebook: exchange a short-lived user token (from Graph API Explorer)
for a long-lived one, list the user's Pages and their linked Instagram professional accounts,
and save the chosen Page token + ids in data/meta.json (gitignored).

A Page token obtained from a long-lived user token does not expire (until the password
changes or the app is removed)."""
import os
import time

from . import base
from .base import GRAPH, PlatformError, call


def _app():
    app_id, app_secret = os.environ.get("META_APP_ID"), os.environ.get("META_APP_SECRET")
    if not app_id or not app_secret:
        raise PlatformError("META_APP_ID / META_APP_SECRET missing in .env "
                            "(see docs/INSTAGRAM-FACEBOOK-SETUP.md)")
    return app_id, app_secret


def exchange(short_token):
    app_id, app_secret = _app()
    r = call("GET", f"{GRAPH}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret,
        "fb_exchange_token": short_token.strip()})
    if not r.get("access_token"):
        raise PlatformError(f"token exchange failed: {r}")
    return r["access_token"]


def list_pages(user_token):
    """[{id, name, access_token, ig_id, ig_username}] for every Page the user manages."""
    r = call("GET", f"{GRAPH}/me/accounts", params={
        "fields": "id,name,access_token,instagram_business_account{id,username}",
        "limit": 100, "access_token": user_token})
    out = []
    for p in r.get("data", []):
        ig = p.get("instagram_business_account") or {}
        out.append({"id": p["id"], "name": p.get("name", ""), "access_token": p.get("access_token"),
                    "ig_id": ig.get("id"), "ig_username": ig.get("username")})
    return out


def save(user_token, page):
    data = {"user_token": user_token, "page_id": page["id"], "page_name": page["name"],
            "page_token": page["access_token"], "ig_user_id": page.get("ig_id"),
            "ig_username": page.get("ig_username"), "saved_at": int(time.time())}
    base.save_secret("meta.json", data)
    return data


def describe(data):
    ig = f"Instagram @{data['ig_username']}" if data.get("ig_user_id") else \
        "no Instagram account linked to this Page"
    return f"Facebook Page '{data['page_name']}' + {ig}"


def connect_cli(inp=input, out=print):
    out("Paste a user access token from Graph API Explorer (permissions: instagram_basic, "
        "instagram_content_publish, pages_show_list, pages_read_engagement, pages_manage_posts, "
        "publish_video, business_management):")
    short = inp("> ").strip()
    if not short:
        raise PlatformError("no token pasted")
    long_tok = exchange(short)
    pages = list_pages(long_tok)
    if not pages:
        raise PlatformError("no Facebook Pages found for this login (is the token missing pages_show_list?)")
    for i, p in enumerate(pages, 1):
        ig = f"@{p['ig_username']}" if p.get("ig_id") else "(no Instagram linked)"
        out(f"  {i}. {p['name']}  {ig}")
    pick = 1
    if len(pages) > 1:
        s = inp(f"Which Page? [1-{len(pages)}] ").strip() or "1"
        pick = int(s)
        if not 1 <= pick <= len(pages):
            raise PlatformError("invalid choice")
    data = save(long_tok, pages[pick - 1])
    return "Connected: " + describe(data)

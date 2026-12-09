# Instagram Reels + Facebook Page Reels setup

ClipPilot posts to Instagram and Facebook through Meta's official Graph API. One connection
covers both: you connect a **Facebook Page**, and the **Instagram account linked to that Page**.
It takes about 20 minutes once. You do every step yourself; nothing here is shared with anyone.

What you need:

- A Facebook account that manages a **Facebook Page** (create one at facebook.com/pages/create if
  you don't have one).
- An **Instagram Professional account** (Business or Creator) **linked to that Page**.
  Personal Instagram accounts cannot post through the API.

## 1. Make Instagram a Professional account and link it to your Page

1. Instagram app → your profile → ☰ → **Settings and privacy** → **Account type and tools** →
   **Switch to professional account** → pick Creator or Business.
2. Link it to the Page: Instagram → **Edit profile** → **Page** → choose your Facebook Page
   (or from Facebook: Page → **Settings** → **Linked accounts** → Instagram → Connect).

## 2. Create a Meta developer app

1. Go to <https://developers.facebook.com>, log in with the Facebook account that manages the Page,
   and register as a developer if asked (free).
2. **My Apps** → **Create app**. Give it any name (e.g. "ClipPilot <your name>").
3. When asked for a use case / app type, choose the options for **managing a Page and Instagram
   content** (Meta's wording changes; "Other" → **Business** also works).
4. Add the products **Facebook Login for Business** (or Facebook Login) and **Instagram**
   (Instagram API / Instagram Graph API) if they are not added already.
5. Leave the app in **Development mode**. That is fine: it can post to accounts of people who have
   a role on the app, and you are its admin. No App Review is needed for your own accounts.
6. **App settings** → **Basic**: copy the **App ID** and **App secret** into `.env` in the
   ClipPilot folder (copy `.env.example` to `.env` if you have no `.env` yet):

   ```
   META_APP_ID=1234567890
   META_APP_SECRET=abcdef...
   ```

## 3. Get a user token from Graph API Explorer

1. Open <https://developers.facebook.com/tools/explorer/>.
2. Top right: **Meta App** → pick your app. **User or Page** → **User Token**.
3. Under **Permissions**, add all of these:
   - `pages_show_list`
   - `pages_read_engagement`
   - `pages_manage_posts`
   - `publish_video`
   - `instagram_basic`
   - `instagram_content_publish`
   - `business_management` (needed when the Page is in a Business portfolio; harmless otherwise)
4. Press **Generate Access Token**, log in, and in the pop-up **select your Page and your Instagram
   account** and allow everything.
5. Copy the token (long text starting with `EAA...`). It is short-lived (about 1 hour), so do the
   next step right away.

## 4. Connect ClipPilot

Either:

- **Control panel** → Settings → Platforms → **Connect** next to Instagram or Facebook → paste the
  token → **Next** → pick your Page → **Save**, or
- run `scripts\windows\run_daily.bat --connect-meta` (Linux/macOS: `scripts/linux/run_daily.sh --connect-meta`), paste the
  token, pick the Page.

ClipPilot swaps the token for a long-lived one, then saves the Page's token and the ids of the Page
and its Instagram account in `data/meta.json` (gitignored, never commit it). A Page token made
this way does not expire, unless you change your Facebook password, remove the app, or remove
its permissions. Then just connect again.

The Platforms list should now show "connected as …" for Facebook and Instagram. If Instagram
says "no Instagram linked", go back to step 1.2, then generate a new token and connect again.

## 5. Switch them on

Control panel → Settings → Platforms → tick **Instagram** and/or **Facebook** → **Save settings**
(or set `enabled: true` under `platforms:` in `config.yaml`).

Tip: test first with one clip: Dashboard → **Make clips** → **Clip it now**. Instagram and Facebook posts are
**public as soon as they are published** (there is no private mode like YouTube's).

## What gets posted

- **Instagram Reel** (also shown on your profile grid: `share_to_feed: true`). Caption: AI title,
  description, credit + link to the original video, and up to 30 hashtags (limit 2200 characters).
- **Facebook Page Reel** with the same text as its description.

Meta limits: Instagram allows about 50 API posts per 24 hours, Facebook Page Reels 30 per 24 hours;
Reels must be 3-90 seconds (ClipPilot makes 30-59 second clips).

## Problems

- **"(#10) Application does not have permission"** / **"(#200)"**: a permission was missing in
  step 3. Generate a new token with all the permissions listed, and connect again.
- **"Error validating access token: session has been invalidated"**: password changed or app
  removed. Connect again.
- **"META_APP_ID / META_APP_SECRET missing"**: step 2.6.
- Any other error is in the log (`data/clipper.log`, lines starting with `[instagram]` or
  `[facebook]`). One platform failing never stops the others.

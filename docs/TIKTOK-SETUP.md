# TikTok setup

ClipPilot posts to TikTok with TikTok's official **Content Posting API** (Direct Post).
About 15 minutes once. You do every step yourself.

> **Important: posts are private until TikTok audits your app.** Apps that TikTok has not audited
> can only post with privacy **SELF_ONLY** (only you can see the video). So ClipPilot posts as
> SELF_ONLY by default: open the TikTok app and change each video to public yourself, or apply for
> the audit (step 6). Unaudited apps are also limited to a few posting users and posts per day.

## 1. Create a TikTok developer app

1. Go to <https://developers.tiktok.com>, log in (any TikTok account) and accept the developer terms.
2. **Manage apps** → **Connect an app** (create an app). Pick an individual/organisation, give it a
   name (e.g. "ClipPilot <your name>"), an icon, and a short description.
3. Under **Platforms**, choose **Desktop** (ClipPilot runs on your computer).
4. **Add products**: add **Login Kit** and **Content Posting API**.
5. In **Content Posting API**, turn on **Direct Post**.
6. **Scopes**: make sure `user.info.basic` and `video.publish` are added.
7. **Login Kit → Redirect URI**: add exactly

   ```
   http://localhost:8765/callback/
   ```

   (If port 8765 is used on your computer, pick another port and use the same URI in step 2.)
8. Submit the app for the sandbox/review the console asks for. While waiting you can use the
   **Sandbox** tab: create a sandbox, add your TikTok account as a **target user**, and use the
   sandbox client key/secret below.

## 2. Put the keys in `.env`

From the app page copy the **Client key** and **Client secret** into `.env` in the ClipPilot folder
(copy `.env.example` to `.env` if you have none):

```
TIKTOK_CLIENT_KEY=aw...
TIKTOK_CLIENT_SECRET=...
TIKTOK_REDIRECT_URI=http://localhost:8765/callback/
```

## 3. Connect your TikTok account

- **Control panel** → Settings → Platforms → **Connect** next to TikTok, or
- `scripts\windows\run_daily.bat --connect-tiktok` (Linux/macOS: `scripts/linux/run_daily.sh --connect-tiktok`).

A browser opens with TikTok's login. Log in with the TikTok account you want to post to and allow
access. The page then says "TikTok connected". The login is saved in `data/tiktok_token.json`
(gitignored, never commit it) and is refreshed automatically. It lasts about a year; after that,
or if you remove the app's access in TikTok, press Connect again.

## 4. Switch it on

Control panel → Settings → Platforms → tick **TikTok** → **Save settings**
(or `enabled: true` under `platforms: tiktok:` in `config.yaml`).

Test with one clip first (Dashboard → **Make clips** → **Clip it now**), then check your TikTok profile.

## 5. Privacy setting

`config.yaml` → `platforms: tiktok: privacy:` is one of `SELF_ONLY` (default), `MUTUAL_FOLLOW_FRIENDS`,
`FOLLOWER_OF_CREATOR`, `PUBLIC_TO_EVERYONE`. Anything other than `SELF_ONLY` works **only after
TikTok has audited your app**; before that the post fails with a clear message in the log.

## 6. Getting audited (to post publicly)

In the developer portal, open your app → **Content Posting API** → apply for the audit. TikTok
checks that the app follows their UX guidelines for posting tools. Approval is not guaranteed for
automated reposting tools. Until then, publish the private videos by hand in the TikTok app.

## What gets posted

The video with the AI title, hashtags (including `#fyp`, change `extra_hashtags` in `config.yaml`)
and a credit line for the original creator (TikTok text limit 2200 characters).

## Problems

- **"TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET missing"**: step 2.
- **Browser shows "redirect_uri" error**: the URI in the TikTok app (step 1.7) and `.env` must be
  exactly the same, including the last `/`.
- **Login page error about `code_challenge`**: TikTok's desktop login expects a hex code challenge
  (ClipPilot's default). If TikTok changes this, add `TIKTOK_PKCE=base64url` to `.env` and connect again.
- **"privacy ... not allowed"**: your app is not audited; use `SELF_ONLY`.
- **"spam_risk_too_many_posts"** / **"reached_active_user_cap"**: TikTok's limits for unaudited
  apps. Post fewer clips, or wait.
- Everything else: `data/clipper.log`, lines starting with `[tiktok]`.

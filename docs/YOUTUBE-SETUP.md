# Connect your YouTube channel (one time, about 10 minutes)

ClipPilot uploads through Google's official YouTube API. Google needs a small "app" in
your own Google Cloud account. It is free. **Everyone makes their own**: never share your
`client_secret.json` or `data/youtube_token.json`.

You can do these steps with any Google account (it does not have to be the channel's
account), as long as you add the channel's account as a **test user** in step 3.

## 1. Create a project and turn on the YouTube API

1. Open https://console.cloud.google.com and sign in.
2. At the top, click the project picker → **New project** → name it e.g. `clipper` → **Create**.
   Make sure the new project is selected at the top.
3. Menu ☰ → **APIs & Services** → **Library** → search **YouTube Data API v3** → **Enable**.

## 2. Consent screen

1. Menu ☰ → **APIs & Services** → **OAuth consent screen** (it may be called
   **Google Auth Platform**) → **Get started**.
2. App name: anything (e.g. `clipping`). Support email: yours.
3. Audience: **External**.
4. Contact email: yours → agree → **Create**.

## 3. Add the channel's Google account as a test user

1. In the same area open **Audience** → **Test users** → **Add users**.
2. Type the Gmail address that owns your YouTube channel → **Save**.

If you skip this you get *"Access blocked: … has not completed the Google verification
process"* when you sign in.

## 4. Create the key file

1. Open **Clients** (or **Credentials** → **Create credentials** → **OAuth client ID**).
2. Application type: **Desktop app** → name: anything → **Create**.
3. Click **Download JSON**.
4. Rename the downloaded file to `client_secret.json` and put it in the ClipPilot folder
   (next to `config.yaml`).

## 5. Sign in once

In ClipPilot: Settings → Platforms → **Connect** next to YouTube.
(Without the panel: `scripts\windows\run_daily.bat --login`, or `scripts/linux/run_daily.sh --login`.)

A browser opens. Choose the channel's account. Google shows *"Google hasn't verified this
app"* → **Continue** → tick the YouTube permission → **Continue**. You should see
"YouTube connected."

## Two Google limits you should know about

**1. Uploads stay private at first.** Google keeps every video uploaded through a new,
unreviewed API project **private**. ClipPilot uploads them, and you open
[YouTube Studio](https://studio.youtube.com) and set each one to Public (about 10 seconds
per clip). To lift this, Google must review your project with the
[YouTube API audit form](https://support.google.com/youtube/contact/yt_api_form). After that,
switch **Auto-publish as Public** on in the control panel.

**2. Testing mode signs you out after 7 days.** While the app is in "Testing", Google ends
the sign-in after a week and uploads stop until you press **Reconnect YouTube**. To avoid this:
consent screen → **Audience** → **Publish app** → confirm. You do not need to submit it for
verification for your own use. You will just keep seeing the "hasn't verified this app"
warning when you sign in.

**Daily limit:** the free API quota allows about 6 uploads a day per project, plenty for
1-3 clips.

# Bib watch: Barcelona half marathon 2027

This checks the race's resale marketplace about every 5 minutes on GitHub's servers, so it works while your Mac is off. When a bib is listed, it messages your phone on Telegram. It also sends a short "still running" note every morning and stops on its own after Feb 8, 2027.

**It only alerts you. Claiming the bib is up to you:** open the link, click the bib, fill in your details and pay.

Setup takes about 15 minutes, in 5 steps.

---

## 1. Make your Telegram bot (on your phone, 2 min)
1. In Telegram, search for **@BotFather** (it has a blue check mark) and open it.
2. Send `/newbot`.
3. Give it any name, like `Bib Watch`.
4. Give it a username that ends in `bot`, like `my_bibwatch_bot`.
5. BotFather replies with a **token**, a long code like `123456:ABC-xyz…`. **Treat it like a password.** Don't post it anywhere. You'll paste it into GitHub in step 3.
6. Tap the link to your new bot and press **Start** (or send it "hi"). This step is required, because a bot can't message you until you've messaged it.

## 2. Put the files on GitHub (5 min)
1. Sign in or sign up at **github.com**.
2. Click **+** (top right), then **New repository**.
   - Name: `bib-watch`
   - Choose **Public**. Public repos get unlimited free run time, while private ones would hit the free monthly limit at this checking speed. Your token stays hidden either way.
   - Tick **Add a README file**.
   - Click **Create repository**.
3. Click **Add file**, then **Upload files**. Drag in **`check_bibs.py`** from this folder and click **Commit changes**.
4. Click **Add file**, then **Create new file**.
   - In the name box, type exactly: `.github/workflows/watch.yml` (the slashes create the folders).
   - Open [watch.yml](.github/workflows/watch.yml) from this folder, copy **everything**, and paste it in.
   - Click **Commit changes**.

## 3. Add your bot token as a secret (1 min)
1. In your repo, open **Settings**, then **Secrets and variables**, then **Actions**.
2. Click **New repository secret**.
3. Name: `TELEGRAM_BOT_TOKEN`. Secret: paste the token from BotFather. Click **Add secret**.

## 4. Find your chat ID (2 min)
1. Open the **Actions** tab. If GitHub asks, click to enable workflows.
2. Click **Bib watch** on the left, then **Run workflow**. Set **mode** to `chat-id` and click **Run workflow**.
3. After about 30 seconds, click the run, then **watch**, then the **Check the marketplace** step. You'll see a line like `Chat ID: 987654321`.
   - If it says "No messages found," send your bot a message in Telegram and run it again.
4. Go back to **Settings**, then **Secrets and variables**, then **Actions**, and add a second secret:
   - Name: `TELEGRAM_CHAT_ID`
   - Secret: the number from step 3

## 5. Test it (1 min)
In **Actions**, run **Bib watch** again with mode `test`. Your phone should get:
> ✅ Bib watch test: Telegram alerts work.

**That's it.** It now checks about every 5 minutes on its own. GitHub can take up to about 15 minutes to start the first automatic run, and it sometimes runs a few minutes late when its servers are busy.

---

## What the alerts look like
- **🏃 BIB AVAILABLE**: the bib's ref, fee type (Full Experience, Race Experience or Race Entry), price, whether it needs validation, and the link. **Act fast.**
- **✅ Bib watch is running**: once a day, around 9:00 Barcelona time.
- **⚠️ The last 6 checks failed**: the site may be down or its layout may have changed. Check the marketplace yourself and tell Claude.

Any tier gets you the **finisher medal**. Every runner who crosses the line gets one.

## Turning it off
Open **Actions**, then **Bib watch**, then the **⋯** menu, then **Disable workflow**. It also stops on its own after Feb 8, 2027.

## Files
- `check_bibs.py`: the checker (Python, no extra packages)
- `.github/workflows/watch.yml`: the schedule that runs it every 5 minutes
- `state.json`: created automatically. It remembers which bibs you were already told about, so you don't get duplicate alerts. Its daily update also keeps GitHub from pausing the schedule, which it does to repos with no activity for 60 days.

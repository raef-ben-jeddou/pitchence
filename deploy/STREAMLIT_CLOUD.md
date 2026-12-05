# Deploying Pitchence on Streamlit Community Cloud (free)

Community Cloud runs `app.py` straight from a GitHub repository; there is no build step.
(`deploy/Dockerfile` and `scripts/deploy_space.py` are for Hugging Face Spaces, which now
needs a PRO subscription for Docker apps; ignore them here.)

## What visitors get

- **Visitors** always replay the recorded AI responses: the whole demo works and costs nothing.
  Typing and speaking an answer are hidden for them.
- **You** open the sidebar's **Presenter** section and enter the presenter code. That unlocks the
  "Replay the recorded demo" toggle *for your browser session only*, so you can answer live.

## One-time setup (about 15 minutes)

1. **GitHub repository** with this project on the `master` branch. A private repository works;
   Community Cloud asks for permission to read it.
2. **API key (recommended):** in the Anthropic Console, create a separate key for the app with a
   spend limit, so you can revoke it after the challenge without touching your laptop's key.
3. Go to **share.streamlit.io** → sign in with GitHub → **Create app** → *Deploy a public app
   from GitHub*:
   - Repository: your repo · Branch: `master` · Main file path: `app.py`
   - App URL: pick something short, e.g. `pitchence`
4. Open **Advanced settings** before deploying:
   - **Python version: 3.12** (required: the CPU-only torch in `requirements.txt` is built for 3.12)
   - **Secrets**, paste and fill in:

         ANTHROPIC_API_KEY = "your key"
         PITCHENCE_LIVE_PASSWORD = "your presenter code, 8+ characters"
         PITCHENCE_MODEL = "claude-sonnet-5-5"

     Root-level secrets become environment variables, which is where the app reads them.
5. **Deploy.** The first start installs the packages and downloads two small AI models; watch the
   log panel. When the Setup page appears, click through one run.
6. **Sharing:** in the app's **Settings → Sharing**, check that anyone with the link can view it.

## Before the presentation

- Apps sleep after 12 hours without visitors. **Open the URL 15 minutes before** and click through
  one run; waking a sleeping app takes a few minutes.
- Unlock live mode with the presenter code on the device you present from.
- The voice recorder needs the browser's microphone permission; allow it once beforehand.
- Keep the laptop version ready as the fallback: `streamlit run app.py` also works offline.

## After the challenge

Revoke the app's API key in the Anthropic Console, or remove `ANTHROPIC_API_KEY` from the app's
secrets. Visitors can still replay the recorded demo without it.

## If something goes wrong

- **Install fails on torch:** the app isn't on Python 3.12. Delete the app and redeploy with 3.12
  (the Python version can't be changed on an existing app).
- **"This app has gone over its resource limits":** reboot it from **Manage app**. Memory is
  shared by torch, the search model and the speech model; if it keeps happening, tell the
  maintainer so voice can be switched off for the hosted copy.
- **"This step isn't in the recorded demo":** recorded responses cover the demo answers only;
  anything else needs live mode (presenter code).

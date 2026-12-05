# Deploying Pitchence to a Hugging Face Space

The public link runs the same app as your laptop, as a Docker Space (Hugging Face deprecated
its built-in Streamlit option in favour of Docker). Free CPU hardware is enough.

## What visitors get

- **Visitors** always replay the recorded AI responses: the whole demo works and costs nothing.
  Typing or speaking an answer is hidden for them.
- **You** open the sidebar's **Presenter** section and enter the presenter code. That unlocks the
  "Replay the recorded demo" toggle *for your browser session only*, so you can answer live.

## One-time setup (about 20 minutes, mostly the build)

1. **API key (recommended):** in the Anthropic Console, create a separate key for the Space and
   set a spend limit, so you can revoke it after the challenge without touching your laptop's
   key. Put it in `.env` as `ANTHROPIC_API_KEY` while you run step 3, or keep the same key if
   you prefer.
2. **Log in to Hugging Face** with a token that has *write* access
   (huggingface.co → Settings → Access Tokens):

       .venv\Scripts\hf.exe auth login

3. **Commit, preview, then deploy and set the secrets:**

       .venv\Scripts\python.exe scripts\deploy_space.py <your-hf-user>/pitchence --dry-run
       .venv\Scripts\python.exe scripts\deploy_space.py <your-hf-user>/pitchence --secrets

   You'll be asked for a presenter code (8+ characters, not echoed). The key, the code and the
   model name are stored as Space secrets and variables, never in the files.

4. **Wait for the build** on the Space page (Logs tab): installing torch and downloading the two
   models takes several minutes. The app shows "Running" when ready.

Later updates: commit, then run step 3 without `--secrets`.

## Before the presentation

- **15 minutes before:** open the Space URL and click through one run. Free Spaces sleep after a
  period without visitors, and waking one takes a few minutes.
- Unlock live mode with the presenter code on the device you present from.
- The voice recorder needs the browser's microphone permission; allow it once beforehand.
- Keep your laptop version ready as the fallback: `streamlit run app.py`, which also works offline.

## After the challenge

Revoke the Space's API key in the Anthropic Console, or delete the `ANTHROPIC_API_KEY` secret in
the Space settings. Visitors can still replay the recorded demo without it.

## If something goes wrong

- **Build fails on a package version:** the pins in `deploy/requirements-space.txt` are the
  tested local versions; relax the failing one and redeploy.
- **Voice upload fails with "403":** hard-refresh the page (stale cookies after a rebuild). XSRF
  protection is already turned off in the Dockerfile for this reason (an accepted risk, explained
  there: nothing privileged relies on a cookie). If it still fails, add
  `"--server.enableCORS=false"` to the Dockerfile's CMD and redeploy.
- **"This step isn't in the recorded demo":** the recorded responses cover the demo answers;
  anything else needs live mode (presenter code).

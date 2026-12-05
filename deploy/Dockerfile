# Pitchence PoC on a Hugging Face Docker Space (the built-in Streamlit SDK is deprecated).
FROM python:3.12-slim

# Spaces run the container as user 1000; build everything as that user so it can write
# its model cache and chroma_db at runtime.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

# CPU-only torch first: otherwise sentence-transformers pulls the multi-GB CUDA build.
# (Unpinned: the CPU index may not carry the exact local Windows version; any recent torch works.)
RUN pip install --no-cache-dir --user torch --index-url https://download.pytorch.org/whl/cpu
COPY --chown=user deploy/requirements-space.txt requirements-space.txt
RUN pip install --no-cache-dir --user -r requirements-space.txt

# Download both models at build time so the Space never downloads them while you present.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')" \
 && python -c "from faster_whisper import WhisperModel; WhisperModel('base.en', device='cpu', compute_type='int8')"

COPY --chown=user . .

EXPOSE 8501
# XSRF protection off, as Hugging Face's docs recommend for Streamlit Spaces: the app runs in an
# iframe on another domain, third-party cookies are blocked, and Streamlit's upload endpoint (used
# by the voice recorder) otherwise answers 403. Passed as a flag because the config.toml setting
# is reported to be ignored on Spaces.
# Accepted risk: XSRF only guards file uploads. Nothing privileged depends on a cookie: live AI
# calls are unlocked by the presenter code, held in server-side session state, and visitors
# replay recorded responses. CORS protection stays on (uploads go to the app's own origin).
CMD ["python", "-m", "streamlit", "run", "app.py", \
     "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true", \
     "--server.enableXsrfProtection=false"]

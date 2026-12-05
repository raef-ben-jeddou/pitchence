"""Upload the app to a Hugging Face Docker Space in a single commit (one rebuild).

    hf auth login                                         # once, with a write token
    python scripts/deploy_space.py <user>/pitchence --secrets   # first time: also set secrets
    python scripts/deploy_space.py <user>/pitchence             # later updates

Only files tracked by git are uploaded (never .env, .venv or local caches), plus
deploy/Dockerfile and deploy/space_README.md placed at the Space root as Dockerfile and
README.md. The upload is refused if any file contains an Anthropic key.

--secrets sets, as Space secrets (encrypted, never in the repo):
  ANTHROPIC_API_KEY        read from .env (or the environment)
  PITCHENCE_LIVE_PASSWORD  prompted, not echoed: the presenter code that unlocks live AI calls
and PITCHENCE_MODEL as a Space variable.
"""
from __future__ import annotations

import argparse
import getpass
import os
import re
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub import CommitOperationAdd, HfApi

ROOT = Path(__file__).resolve().parent.parent
SKIP_PREFIXES = ("tests/", ".claude/", "deploy/space_README.md", "deploy/Dockerfile", "README.md")
ROOT_FILES = {"Dockerfile": ROOT / "deploy" / "Dockerfile", "README.md": ROOT / "deploy" / "space_README.md"}


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f and not f.startswith(SKIP_PREFIXES)]


# A real key: "sk-ant-" then 20+ key characters (this pattern's own text doesn't match itself).
KEY_PATTERN = re.compile(rb"sk-ant-[A-Za-z0-9_\-]{20,}")


def check_no_keys(paths: list[Path]) -> None:
    leaks = [p for p in paths if KEY_PATTERN.search(p.read_bytes())]
    if leaks:
        sys.exit(f"Refusing to upload: an Anthropic key pattern was found in {leaks}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo_id", help="e.g. yourname/pitchence")
    ap.add_argument("--secrets", action="store_true", help="also set the Space secrets and variable")
    ap.add_argument("--private", action="store_true", help="create the Space as private")
    ap.add_argument("--dry-run", action="store_true", help="list what would be uploaded, upload nothing")
    args = ap.parse_args()

    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                           text=True, check=True).stdout.strip()
    if dirty and not args.dry_run:
        sys.exit("Commit your changes first: only files tracked by git are uploaded.\n" + dirty)

    files = tracked_files()
    ops = [CommitOperationAdd(path_in_repo=f, path_or_fileobj=str(ROOT / f)) for f in files]
    ops += [CommitOperationAdd(path_in_repo=k, path_or_fileobj=str(v)) for k, v in ROOT_FILES.items()]
    check_no_keys([ROOT / f for f in files] + list(ROOT_FILES.values()))
    if args.dry_run:
        print("\n".join(sorted(op.path_in_repo for op in ops)))
        print(f"{len(ops)} files would be uploaded to spaces/{args.repo_id} (no key found in any of them)")
        return

    api = HfApi()
    api.create_repo(args.repo_id, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)

    if args.secrets:
        load_dotenv(ROOT / ".env")
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            sys.exit("ANTHROPIC_API_KEY not found in .env or the environment")
        code = getpass.getpass("Presenter code for live mode (not echoed): ").strip()
        if len(code) < 8:
            sys.exit("Use a presenter code of at least 8 characters")
        api.add_space_secret(args.repo_id, "ANTHROPIC_API_KEY", key)
        api.add_space_secret(args.repo_id, "PITCHENCE_LIVE_PASSWORD", code)
        api.add_space_variable(args.repo_id, "PITCHENCE_MODEL",
                               os.environ.get("PITCHENCE_MODEL", "claude-sonnet-5-5"))
        print("Secrets ANTHROPIC_API_KEY, PITCHENCE_LIVE_PASSWORD and variable PITCHENCE_MODEL set.")

    info = api.create_commit(args.repo_id, repo_type="space", operations=ops,
                             commit_message="Deploy Pitchence PoC")
    print(f"Uploaded {len(ops)} files: {info.commit_url}")
    print(f"Space: https://huggingface.co/spaces/{args.repo_id} (the Docker build takes several minutes)")


if __name__ == "__main__":
    main()

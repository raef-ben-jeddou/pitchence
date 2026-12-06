"""Single entry point for every LLM call in Pitchence.

- Model comes from PITCHENCE_MODEL in .env (never hard-coded elsewhere).
- Output is validated against a pydantic schema (structured outputs).
- Every successful response is recorded under cache/llm/<hash>.json.
  With PITCHENCE_REPLAY=1 the call is served from that record only (no network),
  which is the offline demo fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

MODEL = os.environ.get("PITCHENCE_MODEL", "claude-sonnet-5-5")
CACHE_DIR = ROOT / "cache" / "llm"

T = TypeVar("T", bound=BaseModel)

_client: anthropic.Anthropic | None = None


class LLMError(RuntimeError):
    pass


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # key from ANTHROPIC_API_KEY (loaded from .env)
    return _client


_local = threading.local()


def set_replay(flag: bool | None) -> None:
    """Per-thread override of PITCHENCE_REPLAY. Streamlit runs each browser session's script
    in its own thread, so the app calls this on every run: one visitor's setting can't leak
    into another's, which matters on a public deployment. None = fall back to the env var."""
    _local.replay = flag


def set_cache_dir(path: Path | None) -> None:
    """Per-thread place to record responses. The app points uploaded data rooms at a folder
    outside cache/llm, so a founder's documents never mix with the committed demo recordings.
    None = the default CACHE_DIR."""
    _local.cache_dir = path


def _cache_dir() -> Path:
    return getattr(_local, "cache_dir", None) or CACHE_DIR


def replay_mode() -> bool:
    flag = getattr(_local, "replay", None)
    if flag is not None:
        return flag
    return os.environ.get("PITCHENCE_REPLAY", "0") == "1"


def _key(system: str, user: str, schema: type[BaseModel]) -> str:
    payload = json.dumps(
        {"model": MODEL, "system": system, "user": user, "schema": schema.__name__},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


EXAMPLE_STARTUP = "TerraVolt"  # the name the prompt files are written for


def prompt_for(text: str, startup: str = EXAMPLE_STARTUP) -> str:
    """A prompt file's text, about `startup` instead of the TerraVolt example. TerraVolt gets the
    file unchanged, so the recorded demo's cache keys (a hash of the prompt) stay valid."""
    if startup == EXAMPLE_STARTUP:
        return text
    return text.replace(f"{EXAMPLE_STARTUP}, a fictional startup", f"{startup}, a startup")                .replace(EXAMPLE_STARTUP, startup)


def call_json(system: str, user: str, schema: type[T], *, use_cache: bool = True,
              effort: str = "medium", max_tokens: int = 16000) -> T:
    """Call the model and return a validated `schema` instance."""
    key = _key(system, user, schema)
    cache_dir = _cache_dir()
    path = cache_dir / f"{key}.json"

    if replay_mode():  # offline: never touch the network
        if path.exists():
            return schema.model_validate_json(path.read_text(encoding="utf-8"))
        raise LLMError(f"Replay mode: no cached response for {schema.__name__} ({key})")
    if use_cache and path.exists():
        return schema.model_validate_json(path.read_text(encoding="utf-8"))

    last_err: Exception | None = None
    for _attempt in range(2):  # one retry on validation failure
        response = _get_client().messages.parse(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": effort},
            messages=[{"role": "user", "content": user}],
            output_format=schema,
        )
        if response.stop_reason == "refusal":
            raise LLMError(f"Model refused ({schema.__name__}): {response.stop_details}")
        if response.stop_reason == "max_tokens":
            last_err = LLMError("Output truncated at max_tokens")
            continue
        try:
            result = response.parsed_output
            if result is None:
                raise LLMError("No parsed output")
            result = schema.model_validate(result.model_dump())
        except (ValidationError, LLMError) as e:
            last_err = e
            continue
        cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return result
    raise LLMError(f"LLM call failed for {schema.__name__}: {last_err}")
